"""Changing a cash-out."""

from __future__ import annotations

import uuid
from courtpay.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
from courtpay.services.members.balance import recalculate
from courtpay.services.transfers.port import SqlTransferReads


class CashOutUpdatesMixin:
    """Changing a cash-out."""

    async def update(self, cash_out_id: uuid.UUID, **kwargs) -> CashOut:
        """Update a cash out (only if open)."""
        cash_out = await self._get_with_details(cash_out_id)
        if not cash_out:
            raise ValueError(f"Cash out {cash_out_id} not found")
        if cash_out.status not in {"pending_approval", "open", "closed"}:
            raise ValueError(
                "Cannot edit a cash out that is not pending, open, or closed"
            )
        was_pending = cash_out.status == "pending_approval"

        existing_transfers = await SqlTransferReads(self.session).list_for_cash_out(
            cash_out.id
        )
        self._assert_update_allowed(cash_out, kwargs, existing_transfers)

        # Update basic fields
        self._apply_basic_field_updates(cash_out, kwargs)

        # If line items or paid_by changed, we need to validate and potentially rebuild
        await self._apply_update_changes(cash_out, kwargs)

        await self.session.flush()

        if was_pending:
            # A content change invalidates every vote; a pending cash-out
            # has no settlement transfers to sync until it is approved.
            cash_out.approvals.clear()
            await self.session.flush()
            return await self._get_with_details(cash_out.id)

        # Legacy-open / closed rows keep the old re-sync behaviour.
        cash_out = await self._get_with_details(cash_out.id)
        await self._sync_settlement_transfers(cash_out)
        await self._recalculate_affected_members(cash_out)

        return await self._get_with_details(cash_out.id)

    async def _apply_update_changes(self, cash_out: CashOut, kwargs: dict) -> None:
        """Apply the requested change to the cash out's content."""
        if "line_items_data" in kwargs:
            await self._rebuild_line_items(cash_out, kwargs)
        elif "discount_amount" in kwargs and kwargs["discount_amount"] is not None:
            self._apply_discount_change(cash_out, kwargs["discount_amount"])
        elif "paid_by" in kwargs:
            # If only paid_by changed, still need to validate it
            await self._validate_tenant_members(cash_out.tenant_id, {cash_out.paid_by})

    def _assert_update_allowed(
        self,
        cash_out: CashOut,
        kwargs: dict,
        existing_transfers: list,
    ) -> None:
        """Block changes that conflict with an already completed settlement."""
        if not self._has_completed_transfer(existing_transfers):
            return
        self._assert_payer_unchanged(cash_out, kwargs)
        self._assert_splits_unchanged(kwargs)

    def _assert_payer_unchanged(self, cash_out: CashOut, kwargs: dict) -> None:
        """Block a payer change once a settlement has completed."""
        if (
            "paid_by" in kwargs
            and kwargs["paid_by"] is not None
            and kwargs["paid_by"] != cash_out.paid_by
        ):
            raise ValueError("Cannot change payer after any settlement has completed")

    def _assert_splits_unchanged(self, kwargs: dict) -> None:
        """Block line-item or discount changes once a settlement has completed."""
        if "line_items_data" in kwargs or (
            "discount_amount" in kwargs and kwargs["discount_amount"] is not None
        ):
            raise ValueError(
                "Cannot change line items or discount after any settlement has completed"
            )

    def _apply_basic_field_updates(self, cash_out: CashOut, kwargs: dict) -> None:
        """Copy the plain scalar fields onto the cash out."""
        for key in ["title", "notes", "category", "paid_by"]:
            if key in kwargs and kwargs[key] is not None:
                setattr(cash_out, key, kwargs[key])

    async def _rebuild_line_items(self, cash_out: CashOut, kwargs: dict) -> None:
        """Replace the cash out's line items and splits with the new payload."""
        processed_items = self._prepare_line_items(kwargs["line_items_data"])
        discount_amount = self._normalize_cash_out_discount(
            kwargs.get("discount_amount", cash_out.discount_amount), processed_items
        )

        # Validate all participants (including paid_by)
        all_participant_ids = {cash_out.paid_by}
        for item in processed_items:
            all_participant_ids.update(item["participant_ids"])
        await self._validate_tenant_members(cash_out.tenant_id, all_participant_ids)

        line_shares_list = self._apply_line_item_discounts_to_line_shares(
            processed_items,
            [self._calculate_line_shares(item) for item in processed_items],
        )
        line_shares_list = self._apply_cash_out_discount_to_line_shares(
            line_shares_list,
            discount_amount,
        )

        # Rebuild line items and splits
        # SQLAlchemy delete-orphan will handle deleting existing line_items and their splits
        cash_out.line_items = []
        await self.session.flush()

        for item, line_shares in zip(processed_items, line_shares_list, strict=False):
            line_item = CashOutLineItem(
                description=item["description"],
                quantity=item["quantity"],
                unit_price=item["unit_price"],
                discount_amount=item["discount_amount"],
                amount=item["amount"],
                sort_order=item["sort_order"],
            )
            cash_out.line_items.append(line_item)

            for participant_id in item["participant_ids"]:
                split = CashOutLineSplit(
                    member_id=participant_id,
                    share_amount=line_shares[str(participant_id)],
                )
                line_item.splits.append(split)

        cash_out.discount_amount = discount_amount
        cash_out.total_amount = self._calculate_cash_out_total(
            processed_items, discount_amount
        )

    def _apply_discount_change(self, cash_out: CashOut, discount_amount: int) -> None:
        """Redistribute the shares for a changed cash-out discount."""
        processed_items = self._line_items_from_cash_out(cash_out)
        normalized_discount = self._normalize_cash_out_discount(
            discount_amount, processed_items
        )
        line_shares_list = self._apply_cash_out_discount_to_line_shares(
            [self._line_split_map(line_item) for line_item in cash_out.line_items],
            normalized_discount - cash_out.discount_amount,
        )
        for line_item, line_shares in zip(
            cash_out.line_items, line_shares_list, strict=False
        ):
            for split in line_item.splits:
                split.share_amount = line_shares[str(split.member_id)]
        cash_out.discount_amount = normalized_discount
        cash_out.total_amount = self._calculate_cash_out_total(
            processed_items, normalized_discount
        )

    async def transfer_ownership(
        self,
        cash_out_id: uuid.UUID,
        requester_member_id: uuid.UUID,
        new_paid_by: uuid.UUID,
    ) -> CashOut:
        """Transfer cash out ownership to another member."""
        cash_out = await self._get_with_details(cash_out_id)
        if not cash_out:
            raise ValueError(f"Cash out {cash_out_id} not found")

        await self.check_can_edit(cash_out, requester_member_id)

        await self._validate_tenant_members(cash_out.tenant_id, {new_paid_by})

        cash_out.paid_by = new_paid_by
        await self.session.flush()

        if cash_out.status == "pending_approval":
            cash_out.approvals.clear()
            await self.session.flush()
        elif cash_out.status == "closed":
            await self._sync_settlement_transfers(cash_out)
            for member_id in self._get_affected_member_ids(cash_out):
                await recalculate(self.session, member_id)

        return await self._get_with_details(cash_out.id)
