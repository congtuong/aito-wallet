"""The cash-out lifecycle."""

from __future__ import annotations

import uuid

from sqlalchemy import select

from courtpay.models.cash_out import CashOut
from courtpay.models.tenant_member import TenantMember
from courtpay.services.members.balance import recalculate
from courtpay.services.notifications.outbox import NotificationOutbox
from courtpay.services.transfers.port import SqlTransferReads
from courtpay.shared.activity import log_activity
from courtpay.shared.roles import is_staff


class CashOutLifecycleMixin:
    """The cash-out lifecycle."""

    async def create(
        self,
        tenant_id: uuid.UUID,
        created_by: uuid.UUID,
        paid_by: uuid.UUID,
        title: str | None,
        category: str,
        line_items_data: list[dict],
        notes: str | None = None,
        discount_amount: int = 0,
        total_amount: int | None = None,
    ) -> CashOut:
        """Create a new cash out with line items and per-line equal splits."""
        if not line_items_data:
            raise ValueError("At least one line item is required")

        processed_items = self._prepare_line_items(line_items_data)
        discount_amount = self._normalize_cash_out_discount(
            discount_amount, processed_items
        )
        all_member_ids = self._collect_member_ids(paid_by, processed_items)

        await self._validate_tenant_members(tenant_id, all_member_ids)
        computed_total = self._calculate_cash_out_total(
            processed_items, discount_amount
        )
        confirmed_total_error = self._confirmed_total_error(
            computed_total, total_amount
        )
        if confirmed_total_error is not None:
            raise ValueError(confirmed_total_error)
        total_amount = computed_total
        effective_title = title or processed_items[0]["description"]
        line_shares_list = self._compute_line_shares_list(
            processed_items, discount_amount
        )

        cash_out = CashOut(
            tenant_id=tenant_id,
            created_by=created_by,
            paid_by=paid_by,
            title=effective_title,
            category=category,
            total_amount=total_amount,
            discount_amount=discount_amount,
            status="pending_approval",
            notes=notes,
        )
        self.session.add(cash_out)
        await self.session.flush()

        await self._persist_line_items(cash_out, processed_items, line_shares_list)

        await self.session.flush()

        cash_out = await self._get_with_details(cash_out.id)

        await log_activity(
            self.session,
            tenant_id,
            created_by,
            "created",
            "cash_out",
            cash_out.id,
            {"title": effective_title, "amount": total_amount},
        )

        # Outbox: insert notification row(s) in same TX. Worker cron drains.
        await NotificationOutbox(self.session).enqueue(
            tenant_id=cash_out.tenant_id,
            member_id=cash_out.paid_by,
            type="cash_out_created",
            title=f"Hóa đơn mới: {cash_out.title}",
            message=(
                f"Bạn đã tạo hóa đơn '{cash_out.title}' "
                f"với tổng {cash_out.total_amount:,} VND."
            ),
            notif_metadata={"cash_out_id": str(cash_out.id)},
            channels=("in_app", "telegram", "email"),
        )

        # A cash-out whose only voter is its payer has nobody to ask and no
        # debt to create; anything else waits for the participant majority.
        if await self._has_sole_payer_voters(cash_out):
            await self._finalize_close(
                cash_out,
                actor_member_id=created_by,
                via="sole_participant",
            )
        else:
            await self._enqueue_approval_notifications(cash_out)

        return cash_out

    async def validate(
        self,
        tenant_id: uuid.UUID,
        paid_by: uuid.UUID,
        line_items_data: list[dict],
        discount_amount: int = 0,
        total_amount: int | None = None,
    ) -> dict:
        """Dry-run a cash-out draft. Writes nothing.

        Runs the same normalization and split arithmetic ``create`` runs,
        but collects *every* problem instead of raising on the first
        one, so a caller can fix a draft in one pass.

        Returns a dict with ``valid``, ``computed_total``, the
        per-line-item shares, and the list of ``errors``.
        """
        if not line_items_data:
            return {
                "valid": False,
                "computed_total": 0,
                "line_items": [],
                "errors": ["At least one line item is required"],
            }

        errors: list[str] = []
        prepared, line_shares = self._validate_collect_line_items(
            line_items_data, errors
        )

        await self._validate_collect_member_errors(tenant_id, paid_by, prepared, errors)

        normalized_discount = self._validate_collect_discount(
            discount_amount, prepared, errors
        )

        computed_total = (
            self._calculate_cash_out_total(prepared, normalized_discount)
            if prepared
            else 0
        )
        if prepared and len(prepared) == len(line_items_data):
            confirmed_total_error = self._confirmed_total_error(
                computed_total, total_amount
            )
            if confirmed_total_error is not None:
                errors.append(confirmed_total_error)

        # Only report shares when every line item was usable — a partial
        # split would read as a complete one.
        reported_shares = self._validate_reported_shares(
            prepared, line_shares, line_items_data, errors, normalized_discount
        )

        return {
            "valid": not errors,
            "computed_total": computed_total,
            "line_items": self._validate_line_item_payloads(prepared, reported_shares),
            "errors": errors,
        }

    async def reopen(
        self,
        cash_out_id: uuid.UUID,
        requester_member_id: uuid.UUID,
    ) -> CashOut:
        """Reopen a closed or cancelled cash out for editing.

        The outstanding settlement transfers are withdrawn, so the debts
        they represented disappear; balances are recalculated
        accordingly. Re-closing the cash out creates them again.

        A cash out with a settled (or partially settled) transfer cannot
        be reopened: the money has already moved and reopening would
        contradict the payment record.
        """
        cash_out = await self._get_with_details(cash_out_id)
        if not cash_out:
            raise ValueError(f"Cash out {cash_out_id} not found")

        requester = await self.session.get(TenantMember, requester_member_id)
        self._assert_reopen_authorized(cash_out, requester, requester_member_id)

        self._assert_reopen_status(cash_out)

        transfers = await SqlTransferReads(self.session).list_for_cash_out(cash_out.id)
        self._assert_no_settled_transfers(
            transfers,
            "Cannot reopen a cash out with completed or partially paid settlements",
        )

        self._cancel_pending_transfers(transfers)

        cash_out.status = "pending_approval"
        cash_out.closed_at = None
        cash_out.approvals.clear()
        await self.session.flush()

        await self._recalculate_affected_members(cash_out)

        await log_activity(
            self.session,
            cash_out.tenant_id,
            requester_member_id,
            "reopened",
            "cash_out",
            cash_out.id,
        )
        await self._clear_tenant_cache(cash_out.tenant_id)
        return cash_out

    def _assert_reopen_status(self, cash_out: CashOut) -> None:
        """Ensure the cash out is in a state that can be reopened."""
        if cash_out.status not in ("closed", "cancelled"):
            raise ValueError(
                f"Can only reopen closed or cancelled cash outs, got: {cash_out.status}"
            )

    def _assert_reopen_authorized(
        self,
        cash_out: CashOut,
        requester: TenantMember | None,
        requester_member_id: uuid.UUID,
    ) -> None:
        """Ensure the requester may reopen this cash out."""
        if requester is None or requester.tenant_id != cash_out.tenant_id:
            raise ValueError("Member not found")
        if requester.archived_at is not None:
            raise ValueError("Member is archived")

        if not self._is_reopen_authorized(cash_out, requester, requester_member_id):
            raise ValueError(
                "Access denied: only the creator, payer, or admins/owners can "
                "reopen a cash out"
            )

    def _is_reopen_authorized(
        self,
        cash_out: CashOut,
        requester: TenantMember,
        requester_member_id: uuid.UUID,
    ) -> bool:
        """Return whether the requester is the creator, the payer, or an admin."""
        is_creator = cash_out.created_by == requester_member_id
        is_payer = cash_out.paid_by == requester_member_id
        is_admin = is_staff(requester.role)
        return is_creator or is_payer or is_admin

    async def _recalculate_affected_members(self, cash_out: CashOut) -> None:
        """Recompute balances for every member affected by this cash out."""
        for member_id in self._get_affected_member_ids(cash_out):
            await recalculate(self.session, member_id)

    async def _recalculate_member_ids(self, member_ids) -> None:
        """Recompute balances for an explicit set of members.

        Editing a cash-out can drop somebody from it (a removed participant
        or the old payer). Those members are no longer in
        ``_get_affected_member_ids`` but their balance still changed, so the
        caller passes the union of before/after sets.
        """
        for member_id in member_ids:
            await recalculate(self.session, member_id)

    async def resend_closed_notifications(
        self, cash_out_id: uuid.UUID, requester_member_id: uuid.UUID
    ) -> None:
        """Queue a fresh closed-cash-out notification for every debtor.

        Only the payer or the original creator may trigger this; staff acting
        on someone else's invoice cannot spam its debtors.
        """
        cash_out = await self._get_with_details(cash_out_id)
        if not cash_out:
            raise ValueError(f"Cash out {cash_out_id} not found")
        if cash_out.status != "closed":
            raise ValueError("Cannot resend notifications for a non-closed cash out")
        if requester_member_id not in (cash_out.paid_by, cash_out.created_by):
            raise ValueError(
                "Access denied: only the payer or creator can resend notifications"
            )
        await self._enqueue_closed_notifications(cash_out)

    async def _enqueue_closed_notifications(self, cash_out: CashOut) -> None:
        """Enqueue one notification per debtor, with a sepay-matching QR."""
        transfers_by_debtor = await self._load_transfers_by_debtor(cash_out)
        payer = (
            await self.session.get(TenantMember, cash_out.paid_by)
            if cash_out.paid_by
            else None
        )

        outbox = NotificationOutbox(self.session)
        for share_row in self.get_member_shares(cash_out):
            member_id = share_row["member_id"]
            share = share_row["share_amount"]
            if member_id == cash_out.paid_by or share <= 0:
                # No debt was created for this member, so a payment prompt
                # would ask them to transfer 0 VND.
                continue
            transfer = transfers_by_debtor.get(member_id)
            if transfer is None or transfer.status not in (
                "pending",
                "progressing",
                "partially_paid",
            ):
                # Paid (or settled) members must not be asked for money again.
                continue
            amount_due = transfer.remaining_amount
            if amount_due <= 0:
                continue
            qr_payload, bank_details = await self._build_share_qr(
                tenant_id=cash_out.tenant_id,
                transfer=transfer,
                amount=amount_due,
            )
            await outbox.enqueue(
                tenant_id=cash_out.tenant_id,
                member_id=member_id,
                type="cash_out_closed",
                title=f"Hóa đơn đã đóng: {cash_out.title}",
                message=(
                    f"Hóa đơn '{cash_out.title}' đã đóng. "
                    f"Bạn cần thanh toán {amount_due:,} VND."
                ),
                notif_metadata=self._closed_metadata(
                    cash_out, amount_due, transfer, payer, qr_payload, bank_details
                ),
                channels=("in_app", "telegram", "email"),
            )

    def _closed_metadata(
        self,
        cash_out: CashOut,
        amount_due: int,
        transfer,
        payer: TenantMember | None,
        qr_payload: str | None,
        bank_details: dict | None,
    ) -> dict:
        """The context the payment email/Telegram renders for one debtor."""
        metadata: dict = {
            "cash_out_id": str(cash_out.id),
            "share_amount": amount_due,
            "total_amount": cash_out.total_amount,
        }
        if payer:
            metadata["payer_name"] = payer.name
        if transfer is not None:
            from courtpay.services.payments.bankqr import transfer_content

            metadata["transfer_content"] = transfer_content(transfer.id)
        if qr_payload is not None:
            metadata["qr_payload"] = qr_payload
        if bank_details is not None:
            metadata["bank_details"] = bank_details
        return metadata

    async def cancel(
        self,
        cash_out_id: uuid.UUID,
        actor_member_id: uuid.UUID | None = None,
    ) -> CashOut:
        """Cancel a pending/open cash out, or reverse a closed one."""
        cash_out = await self._get_with_details(cash_out_id)
        if not cash_out:
            raise ValueError(f"Cash out {cash_out_id} not found")
        if cash_out.status not in ("pending_approval", "open", "closed"):
            raise ValueError(f"Cannot cancel cash out with status: {cash_out.status}")

        transfers = await SqlTransferReads(self.session).list_for_cash_out(cash_out.id)
        self._assert_no_settled_transfers(
            transfers,
            "Cannot cancel cash out with completed or partially paid settlements",
        )

        cash_out.status = "cancelled"
        self._cancel_pending_transfers(transfers)
        await self.session.flush()

        await self._recalculate_affected_members(cash_out)

        await log_activity(
            self.session,
            cash_out.tenant_id,
            actor_member_id or cash_out.paid_by,
            "cancelled",
            "cash_out",
            cash_out.id,
        )
        await self._revoke_action_links(cash_out)
        return cash_out

    async def delete(
        self, cash_out_id: uuid.UUID, actor_member_id: uuid.UUID | None = None
    ) -> bool:
        """Delete a pending or legacy-open cash out.

        ``actor_member_id`` is the authenticated member who asked for the
        delete; the audit row names them, not the original creator.
        """
        cash_out = await self._get_with_details(cash_out_id)
        if not cash_out:
            return False
        if cash_out.status not in ("pending_approval", "open"):
            raise ValueError("Cannot delete a cash out that is not pending or open")

        await self._revoke_action_links(cash_out)

        # Capture affected members BEFORE cascade wipes line splits,
        # so we can recompute balances after deletion.
        affected_member_ids = self._get_affected_member_ids(cash_out)
        tenant_id = cash_out.tenant_id

        # Remove any transfers (pending/partial) tied to this cash-out.
        # Once the cash-out is gone their source is meaningless, and leaving
        # them behind leaves stale debt on member balances.
        from courtpay.models.transfer import Transfer

        transfer_stmt = select(Transfer).where(Transfer.cash_out_id == cash_out_id)
        transfers = (await self.session.execute(transfer_stmt)).scalars().all()
        for transfer in transfers:
            await self.session.delete(transfer)
        await self.session.flush()

        await self.session.delete(cash_out)
        await self.session.flush()

        for member_id in affected_member_ids:
            await recalculate(self.session, member_id)

        await log_activity(
            self.session,
            tenant_id,
            actor_member_id or cash_out.created_by,
            "deleted",
            "cash_out",
            cash_out_id,
        )
        await self._clear_tenant_cache(tenant_id)
        return True
