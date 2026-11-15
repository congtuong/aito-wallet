"""The settlement transfers of a cash-out.

Creating, updating and cancelling the transfers that settle what each
member owes, and the QR the payer shares.
"""

import uuid
from typing import Any
from courtpay.models.cash_out import CashOut
from courtpay.services.transfers.port import SqlTransferReads, new_transfer_service
from courtpay.shared.locks import lock_pair


class CashOutTransfersMixin:
    """The settlement transfers of a cash-out."""

    async def _load_transfers_by_debtor(self, cash_out: CashOut) -> dict:
        """Load the cash out's settlement transfers, keyed by debtor."""
        from sqlalchemy import select

        from courtpay.models.transfer import Transfer

        transfer_stmt = select(Transfer).where(
            Transfer.cash_out_id == cash_out.id,
            Transfer.to_member_id == cash_out.paid_by,
            Transfer.from_member_id.isnot(None),
        )
        return {
            t.from_member_id: t
            for t in (await self.session.execute(transfer_stmt)).scalars().all()
        }

    async def _build_share_qr(
        self,
        tenant_id: uuid.UUID,
        transfer: "Transfer | None",  # noqa: F821
        amount: int,
    ) -> tuple[str | None, dict | None]:
        """Build a VietQR payload for one debtor's share.

        Uses the tenant's default BankConfig. Returns (None, None) if no
        config exists. The QR `content` field follows the existing sepay
        webhook pattern: `BM{transfer.id.hex.upper()}` so a matching bank
        transfer gets matched back to this Transfer by the webhook handler.
        """
        if transfer is None:
            return None, None
        from sqlalchemy import select as _select

        from courtpay.models.bank_config import BankConfig
        from courtpay.services.payments.bankqr import (
            build_bank_qr_payload,
            transfer_content,
        )

        stmt = (
            _select(BankConfig)
            .where(BankConfig.tenant_id == tenant_id, BankConfig.is_default.is_(True))
            .limit(1)
        )
        config = (await self.session.execute(stmt)).scalar_one_or_none()
        if not config:
            return None, None

        content = transfer_content(transfer.id)
        qr_payload = build_bank_qr_payload(
            config.bank_bin,
            config.bank_account_number,
            amount,
            content,
            bank_account_name=config.bank_account_name,
        )
        bank_details = {
            "bank_bin": config.bank_bin,
            "bank_account_number": config.bank_account_number,
            "bank_account_name": config.bank_account_name,
        }
        return qr_payload, bank_details

    def _cancel_pending_transfers(self, transfers: list) -> None:
        """Withdraw the outstanding settlement transfers."""
        for transfer in transfers:
            if transfer.status in ("pending", "progressing"):
                transfer.status = "cancelled"

    def _assert_no_settled_transfers(self, transfers: list, message: str) -> None:
        """Raise when any transfer has already settled (fully or partly)."""
        if any(
            transfer.status in ("completed", "partially_paid") for transfer in transfers
        ):
            raise ValueError(message)

    async def _sync_settlement_transfers(
        self, cash_out: CashOut, *, notify_debtors: bool = False
    ) -> None:
        """Rebuild the settlement transfers of a cash out.

        ``notify_debtors`` sends one debt notification per debtor. It defaults
        to False because the close path already tells every debtor what they
        owe (``cash_out_closed``): notifying per split made a three-line bill
        send three Telegram messages about the same expense.
        """
        from courtpay.tasks.queue import ArqQueue

        transfer_service = new_transfer_service(
            self.session, queue=ArqQueue(), cache=self.cache
        )
        existing_transfers = await SqlTransferReads(self.session).list_for_cash_out(
            cash_out.id
        )

        # Get current split IDs
        current_split_ids = self._collect_current_split_ids(cash_out)

        # Cancel pending transfers whose splits no longer exist
        self._cancel_orphaned_transfers(existing_transfers, current_split_ids)

        # Build mapping of existing transfers by split_id (BEFORE creating new ones)
        transfers_by_split = self._build_transfers_by_split(existing_transfers)

        # Build set of split IDs that should have transfers (member != paid_by)
        active_split_ids: set[uuid.UUID] = set()

        # Create/update transfers for each split where member != paid_by
        for line_item in cash_out.line_items:
            for split in line_item.splits:
                if split.member_id == cash_out.paid_by:
                    # Cancel any existing pending transfer for this split
                    # (member is now the payer, so they shouldn't owe money)
                    self._cancel_unowed_transfer(transfers_by_split.get(split.id))
                    continue
                if split.share_amount <= 0:
                    # Nothing is owed on this split: rounding can leave a
                    # participant at zero (2 VND across five people). The
                    # transfer service rejects non-positive amounts, so a
                    # transfer here would block the cash-out from closing.
                    self._cancel_unowed_transfer(transfers_by_split.get(split.id))
                    continue

                active_split_ids.add(split.id)

                await self._sync_split_transfer(
                    cash_out,
                    split,
                    transfers_by_split.get(split.id),
                    transfer_service,
                )

        await self.session.flush()

        # Re-point every debtor's batch at the transfers that now exist, then
        # (optionally) tell them once. The refresh is unconditional: a batch
        # left pointing at withdrawn transfers makes the next payment look like
        # an overpayment.
        await self._sync_debtor_batches(
            cash_out, transfer_service, notify=notify_debtors
        )

    async def _sync_debtor_batches(
        self, cash_out: CashOut, transfer_service, *, notify: bool
    ) -> None:
        """Reconcile each debtor's batch, and tell them once when asked.

        Debt is created per split, so notifying inside the creation loop sent
        one message per line item — with a batch total that grew between
        messages. One message, using the debtor's aggregate share, is the
        truthful version.
        """
        shares = {
            row["member_id"]: row["share_amount"]
            for row in self.get_member_shares(cash_out)
        }
        for member_id, share in shares.items():
            if member_id == cash_out.paid_by or share <= 0:
                continue
            if not notify:
                await transfer_service.refresh_settlement_batch(
                    tenant_id=cash_out.tenant_id,
                    from_id=member_id,
                    to_id=cash_out.paid_by,
                    created_by=cash_out.created_by,
                )
                continue
            await transfer_service.notify_debtor_batch_settlement(
                tenant_id=cash_out.tenant_id,
                from_id=member_id,
                to_id=cash_out.paid_by,
                transfer_amount=share,
                transfer_desc=f"Settlement for {cash_out.title}",
                created_by=cash_out.created_by,
            )

    def _collect_current_split_ids(self, cash_out: CashOut) -> set[uuid.UUID]:
        """Collect the ids of every split currently on the cash out."""
        current_split_ids: set[uuid.UUID] = set()
        for line_item in cash_out.line_items:
            for split in line_item.splits:
                current_split_ids.add(split.id)
        return current_split_ids

    def _cancel_orphaned_transfers(
        self, existing_transfers: list, current_split_ids: set[uuid.UUID]
    ) -> None:
        """Cancel pending transfers whose splits no longer exist."""
        for transfer in existing_transfers:
            if (
                transfer.status == "pending"
                and transfer.split_id not in current_split_ids
            ):
                transfer.status = "cancelled"

    def _build_transfers_by_split(self, existing_transfers: list) -> dict:
        """Map existing transfers by the split they settle."""
        transfers_by_split: dict[uuid.UUID, "Transfer"] = {}  # noqa: F821
        for transfer in existing_transfers:
            if transfer.split_id:
                transfers_by_split[transfer.split_id] = transfer
        return transfers_by_split

    def _cancel_unowed_transfer(self, existing_transfer) -> None:
        """Cancel the transfer of a split that owes nothing.

        Either the member is now the payer, or rounding left them a zero share
        on a bill smaller than the group.
        """
        if existing_transfer and existing_transfer.status in (
            "pending",
            "progressing",
        ):
            existing_transfer.status = "cancelled"

    async def _sync_split_transfer(
        self,
        cash_out: CashOut,
        split,
        existing_transfer,
        transfer_service: Any,
    ) -> None:
        """Create or update the settlement transfer for one split."""
        if existing_transfer:
            self._update_existing_split_transfer(cash_out, split, existing_transfer)
            return

        await self._create_split_transfer(cash_out, split, transfer_service)

    def _update_existing_split_transfer(
        self,
        cash_out: CashOut,
        split,
        existing_transfer,
    ) -> None:
        """Refresh the amount and payer of an outstanding transfer."""
        # Completed or partially-paid transfers are immutable - skip
        if existing_transfer.status in ("completed", "partially_paid"):
            return

        # Update pending transfer amount and to_member_id
        existing_transfer.amount = split.share_amount
        existing_transfer.to_member_id = cash_out.paid_by

        self._reactivate_withdrawn_transfer(existing_transfer)

    def _reactivate_withdrawn_transfer(self, existing_transfer) -> None:
        """Make a withdrawn transfer owed again when no money moved through it."""
        # A transfer that was withdrawn (the cash out was
        # reopened, or the payer changed) becomes owed again
        # once the cash out is closed. Reactivate it — but
        # only when no money ever moved through it, so a
        # settled transfer is never resurrected.
        if (
            existing_transfer.status == "cancelled"
            and existing_transfer.paid_amount == 0
            and existing_transfer.completed_at is None
        ):
            existing_transfer.status = "pending"

    async def _create_split_transfer(
        self,
        cash_out: CashOut,
        split,
        transfer_service: Any,
    ) -> None:
        """Create a new pending settlement transfer for a split."""
        await lock_pair(
            self.session, cash_out.tenant_id, split.member_id, cash_out.paid_by
        )
        await transfer_service.create(
            tenant_id=cash_out.tenant_id,
            cash_out_id=cash_out.id,
            from_id=split.member_id,
            to_id=cash_out.paid_by,
            amount=split.share_amount,
            description=f"Settlement for {cash_out.title}",
            created_by=cash_out.created_by,
            status="pending",
            settlement_method="bank_transfer",
            source="manual",
            split_id=split.id,
            recalculate_balances=False,
            # One debtor notification per sync, not one per split.
            log_creation=False,
            notify_debtor=False,
        )
