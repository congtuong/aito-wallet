"""Changing a cash-out."""

from __future__ import annotations

import uuid
from courtpay.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
from courtpay.services.members.balance import recalculate
from courtpay.services.transfers.port import SqlTransferReads
from courtpay.shared.activity import log_activity


class CashOutUpdatesMixin:
    """Changing a cash-out."""

    async def update(
        self,
        cash_out_id: uuid.UUID,
        actor_member_id: uuid.UUID | None = None,
        **kwargs,
    ) -> CashOut:
        """Update a cash out (only if open).

        ``actor_member_id`` is the authenticated member making the call; the
        activity row records them, not whoever originally filed the expense.
        """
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
        affected_before = set(self._get_affected_member_ids(cash_out))
        # Presence is not a change: the edit form always submits the payer,
        # the discount and the line items, so fixing a note must not look
        # like new money terms (that would withdraw debts and re-ask the
        # participants for no reason).
        financial_edit = self._changes_money_terms(cash_out, kwargs)
        # A closed cash-out has already issued its debts. Changing what
        # people owe has to go back through approval, or the payer could
        # add a participant who never agreed to anything.
        requires_reapproval = financial_edit and cash_out.status == "closed"
        edited_fields = self._edited_fields(cash_out, kwargs, financial_edit)

        self._assert_update_allowed(
            cash_out, financial_edit, kwargs, existing_transfers
        )

        # The payer must exist in this tenant whenever it is submitted — the
        # old check sat in an ``elif`` chain, so sending a discount in the same
        # body skipped it and a foreign member id was persisted as the payer.
        if kwargs.get("paid_by") is not None:
            await self._validate_tenant_members(cash_out.tenant_id, {kwargs["paid_by"]})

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
            await self._log_edit(cash_out, actor_member_id, edited_fields)
            return await self._get_with_details(cash_out.id)

        if requires_reapproval:
            # Withdraw what was owed, drop the old votes, and hand the new
            # terms back to the participant approval gate. The transfers are
            # cancelled from the pre-edit snapshot: rebuilding the line items
            # deletes their splits, which would otherwise strand them.
            self._cancel_pending_transfers(existing_transfers)
            cash_out.approvals.clear()
            cash_out.status = "pending_approval"
            cash_out.closed_at = None
            await self.session.flush()

            cash_out = await self._get_with_details(cash_out.id)
            # The old votes are gone, so the participants have to be told
            # the terms changed — otherwise the cash-out waits silently.
            await self._enqueue_approval_notifications(cash_out)
            await self._recalculate_member_ids(
                affected_before | set(self._get_affected_member_ids(cash_out))
            )
            await self._log_edit(cash_out, actor_member_id, edited_fields)
            await self._clear_tenant_cache(cash_out.tenant_id)
            return await self._get_with_details(cash_out.id)

        # Legacy-open / closed rows keep the old re-sync behaviour. The edit
        # path has no close notification to piggyback on, so a change to what
        # people owe tells each debtor once. A cosmetic edit (title, notes) or
        # a form re-submit with identical terms must stay silent: the sync
        # rebuilds splits and therefore re-creates transfers either way.
        cash_out = await self._get_with_details(cash_out.id)
        await self._sync_settlement_transfers(cash_out, notify_debtors=financial_edit)
        await self._recalculate_member_ids(
            affected_before | set(self._get_affected_member_ids(cash_out))
        )
        await self._log_edit(cash_out, actor_member_id, edited_fields)

        return await self._get_with_details(cash_out.id)

    def _changes_money_terms(self, cash_out: CashOut, kwargs: dict) -> bool:
        """Whether the request actually changes who owes what.

        Titles, notes and categories are cosmetic. Payer, cash-out discount
        and line items are compared against the loaded row: the edit form
        always submits all three, so presence alone is not evidence of a
        change.
        """
        requested_payer = kwargs.get("paid_by")
        if requested_payer is not None and requested_payer != cash_out.paid_by:
            return True
        requested_discount = kwargs.get("discount_amount")
        if (
            requested_discount is not None
            and requested_discount != cash_out.discount_amount
        ):
            return True
        if "line_items_data" not in kwargs:
            return False
        return self._requested_share_totals(
            cash_out, kwargs
        ) != self._current_share_totals(cash_out)

    def _requested_share_totals(
        self, cash_out: CashOut, kwargs: dict
    ) -> dict[uuid.UUID, int]:
        """Aggregate per-member shares the payload would produce."""
        processed_items = self._prepare_line_items(kwargs["line_items_data"])
        requested_discount = kwargs.get("discount_amount")
        discount_amount = self._normalize_cash_out_discount(
            cash_out.discount_amount
            if requested_discount is None
            else requested_discount,
            processed_items,
        )
        line_shares_list = self._apply_line_item_discounts_to_line_shares(
            processed_items,
            [self._calculate_line_shares(item) for item in processed_items],
        )
        line_shares_list = self._apply_cash_out_discount_to_line_shares(
            line_shares_list,
            discount_amount,
        )

        totals: dict[uuid.UUID, int] = {}
        for item, line_shares in zip(processed_items, line_shares_list, strict=False):
            for participant_id in item["participant_ids"]:
                # ``_prepare_line_items`` may hand back the ids as strings;
                # key the comparison by UUID so it matches the stored splits.
                key = (
                    participant_id
                    if isinstance(participant_id, uuid.UUID)
                    else uuid.UUID(str(participant_id))
                )
                totals[key] = totals.get(key, 0) + line_shares[str(participant_id)]
        return totals

    @staticmethod
    def _current_share_totals(cash_out: CashOut) -> dict[uuid.UUID, int]:
        """Aggregate per-member shares currently stored on the row."""
        totals: dict[uuid.UUID, int] = {}
        for line_item in cash_out.line_items:
            for split in line_item.splits:
                totals[split.member_id] = (
                    totals.get(split.member_id, 0) + split.share_amount
                )
        return totals

    async def _apply_update_changes(self, cash_out: CashOut, kwargs: dict) -> None:
        """Apply the requested change to the cash out's content."""
        if "line_items_data" in kwargs:
            await self._rebuild_line_items(cash_out, kwargs)
        elif "discount_amount" in kwargs and kwargs["discount_amount"] is not None:
            self._apply_discount_change(cash_out, kwargs["discount_amount"])
        # ``paid_by`` is validated by the caller before any field is applied.

    def _assert_update_allowed(
        self,
        cash_out: CashOut,
        financial_edit: bool,
        kwargs: dict,
        existing_transfers: list,
    ) -> None:
        """Block changes that conflict with money already in motion.

        A completed settlement is final. A partially paid or in-review
        transfer means the money has started moving: replacing the splits
        would leave the old debt alive next to a brand-new one.
        """
        if not financial_edit:
            return
        if any(transfer.status == "completed" for transfer in existing_transfers):
            self._assert_payer_unchanged(cash_out, kwargs)
            self._assert_splits_unchanged(kwargs)
            return
        if any(
            transfer.status in ("partially_paid", "progressing")
            for transfer in existing_transfers
        ):
            raise ValueError(
                "Cannot change line items, discount, or payer while a "
                "settlement is in progress or already paid"
            )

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

            participant_slots = item["participant_slots"]
            for participant_id in item["participant_ids"]:
                split = CashOutLineSplit(
                    member_id=participant_id,
                    share_amount=line_shares[str(participant_id)],
                    slot_count=participant_slots.get(str(participant_id), 1),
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

        # The previous payer is usually not a participant (they fronted the
        # bill for the group), so the post-change split set no longer names
        # them. Capture them first or their credit survives the handover.
        affected_before = set(self._get_affected_member_ids(cash_out))
        old_payer = cash_out.paid_by

        cash_out.paid_by = new_paid_by
        await self.session.flush()

        if cash_out.status == "pending_approval":
            cash_out.approvals.clear()
            await self.session.flush()
        elif cash_out.status == "closed":
            # Whoever now owes money owes it to a different person; tell each
            # debtor once — but only when the payer actually changed.
            await self._sync_settlement_transfers(
                cash_out, notify_debtors=new_paid_by != old_payer
            )
            for member_id in affected_before | set(
                self._get_affected_member_ids(cash_out)
            ):
                await recalculate(self.session, member_id)

        await log_activity(
            self.session,
            cash_out.tenant_id,
            requester_member_id,
            "transferred",
            "cash_out",
            cash_out.id,
            {"from_member_id": str(old_payer), "to_member_id": str(new_paid_by)},
        )

        await self._clear_tenant_cache(cash_out.tenant_id)
        return await self._get_with_details(cash_out.id)

    @staticmethod
    def _edited_fields(
        cash_out: CashOut, kwargs: dict, financial_edit: bool
    ) -> list[str]:
        """The fields whose submitted value actually differs from the stored one.

        The edit form submits every field on save, so "presence" is not a
        change; without this, opening a note and saving would fill the audit
        feed with empty ``updated`` rows.
        """
        changed = [
            name
            for name in ("title", "category", "notes")
            if name in kwargs
            and kwargs[name] is not None
            and getattr(cash_out, name) != kwargs[name]
        ]
        if financial_edit:
            changed.extend(
                name
                for name in ("paid_by", "discount_amount", "line_items_data")
                if name in kwargs
            )
        return changed

    async def _log_edit(
        self,
        cash_out: CashOut,
        actor_member_id: uuid.UUID | None,
        edited_fields: list[str],
    ) -> None:
        """Record who changed the expense and which fields moved."""
        if not edited_fields:
            return
        await log_activity(
            self.session,
            cash_out.tenant_id,
            actor_member_id or cash_out.created_by,
            "updated",
            "cash_out",
            cash_out.id,
            {"fields": sorted(edited_fields), "total": cash_out.total_amount},
        )
