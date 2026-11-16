"""Applying a payment to a settlement.

The FIFO order the transfers are paid in, and the credit a
overpayment leaves behind.
"""

import uuid
from datetime import datetime
from courtpay.models.settlement import SettlementBatch, settlement_batch_transfers
from courtpay.shared.time import now_utc
from courtpay.models.transfer import Transfer
from courtpay.shared.activity import log_activity


def _open_transfers(transfers) -> list[Transfer]:
    """Filter transfers that are still pending/progressing/partially paid."""
    return [
        t for t in transfers if t.status in ("pending", "progressing", "partially_paid")
    ]


def _settlement_paid_message(
    amount: int,
    completed_count: int,
    remaining_amount: int,
) -> str:
    """Tell a debtor what a received payment closed, and what is left.

    The amount is the money that actually arrived, which can exceed the
    transfers it closed (the excess becomes a credit) or cover only part of
    the next one — so the remaining figure is stated explicitly rather than
    implying the whole settlement is done.
    """
    settled = (
        f"Đã ghi nhận thanh toán {amount:,} VND — "
        f"{completed_count} khoản nợ đã tất toán"
    )
    if remaining_amount > 0:
        return f"{settled}, còn {remaining_amount:,} VND."
    return f"{settled}."


class SettlementFifoMixin:
    """Applying a payment to a settlement."""

    @staticmethod
    def _sort_fifo_transfers(transfers: list[Transfer]) -> list[Transfer]:
        """Sort linked transfers by created_at (FIFO); include partially_paid ones."""
        return sorted(
            [
                t
                for t in transfers
                if t.status in ("pending", "progressing", "partially_paid")
            ],
            key=lambda t: t.created_at or datetime.min,
        )

    @staticmethod
    def _apply_fifo(
        sorted_transfers: list[Transfer],
        amount: int,
        now: datetime,
    ) -> tuple[list[uuid.UUID], int]:
        """Cover transfers FIFO; returns completed transfer ids and leftover amount."""
        remaining_to_apply = amount
        completed_transfer_ids = []

        for transfer in sorted_transfers:
            if remaining_to_apply <= 0:
                break
            if transfer.remaining_amount <= remaining_to_apply:
                # Fully cover this transfer
                remaining_to_apply -= transfer.remaining_amount
                transfer.status = "completed"
                transfer.paid_amount = transfer.amount
                transfer.completed_at = now
                completed_transfer_ids.append(transfer.id)
            else:
                # Partially cover this transfer
                transfer.status = "partially_paid"
                transfer.paid_amount += remaining_to_apply
                remaining_to_apply = 0

        return completed_transfer_ids, remaining_to_apply

    async def _unlink_completed_transfers(
        self,
        batch_id: uuid.UUID,
        completed_transfer_ids: list[uuid.UUID],
    ) -> None:
        """Unlink fully completed transfers from the batch."""
        for transfer_id in completed_transfer_ids:
            await self.session.execute(
                settlement_batch_transfers.delete().where(
                    settlement_batch_transfers.c.settlement_batch_id == batch_id,
                    settlement_batch_transfers.c.transfer_id == transfer_id,
                )
            )

    async def apply_payment(
        self,
        batch_id: uuid.UUID,
        amount: int,
        *,
        caps_to_outstanding: bool = False,
    ) -> SettlementBatch:
        """Apply a payment to a settlement batch using FIFO transfer completion.

        Supports partial payments (marks the last transfer as partially_paid),
        exact payments, and overpayments (excess becomes a completed top-up credit
        to the payer).

        ``caps_to_outstanding`` is for a human-confirmed payment: the
        amount may not exceed what is still owed, because a surplus would
        manufacture credit from an assertion rather than a receipt.
        Bank webhooks keep the default (a real overpayment is possible).

        Args:
            batch_id: The settlement batch ID
            amount: Payment amount to apply (in VND)

        Returns:
            Updated settlement batch
        """
        if amount <= 0:
            raise ValueError("Payment amount must be greater than zero")

        batch = await self._get_pending_batch(batch_id)

        # Ensure fresh relationship data
        await self.session.refresh(batch, ["transfers"])

        if caps_to_outstanding:
            outstanding = sum(
                transfer.remaining_amount
                for transfer in batch.transfers
                if transfer.status in ("pending", "progressing", "partially_paid")
            )
            if amount > outstanding:
                raise ValueError(
                    f"Payment exceeds the outstanding amount ({outstanding})"
                )

        batch.paid_amount += amount
        now = now_utc()

        # Sort linked transfers by created_at (FIFO); include partially_paid ones
        sorted_transfers = self._sort_fifo_transfers(batch.transfers)

        completed_transfer_ids, remaining_to_apply = self._apply_fifo(
            sorted_transfers, amount, now
        )

        # Unlink fully completed transfers
        await self._unlink_completed_transfers(batch.id, completed_transfer_ids)

        # Overpayment: create a completed top-up credit for the excess
        self._create_overpayment_credit(batch, remaining_to_apply, now)

        # Determine remaining linked transfers
        remaining_linked = _open_transfers(batch.transfers)

        self._update_batch_totals(batch, remaining_linked, now)

        await self.session.flush()

        # Recalculate balances for both members
        await self._recalculate_batch_members(batch)

        # Activity log
        await self._log_payment_applied(
            batch, amount, len(completed_transfer_ids), remaining_to_apply
        )

        # A transfer that has just been paid off is news to its debtor. The
        # bank receipt (webhook) or the creditor's confirmation closed it
        # inside this call, and nothing else in the flow tells the payer it
        # is done — ``complete_batch``'s notification is on a branch the
        # webhook never takes.
        if completed_transfer_ids:
            await self._notify(
                tenant_id=batch.tenant_id,
                member_id=batch.from_member_id,
                type="settlement_confirmed",
                title="Tất toán thành công",
                message=_settlement_paid_message(
                    amount,
                    len(completed_transfer_ids),
                    batch.total_amount,
                ),
                metadata={
                    "batch_id": str(batch.id),
                    "amount": amount,
                    "transfer_count": len(completed_transfer_ids),
                    "remaining_amount": batch.total_amount,
                },
            )

        await self.session.refresh(batch)
        return batch

    def _create_overpayment_credit(
        self,
        batch: SettlementBatch,
        remaining_to_apply: int,
        now: datetime,
    ) -> None:
        """Overpayment: create a completed top-up credit for the excess."""
        if remaining_to_apply <= 0:
            return
        credit = Transfer(
            tenant_id=batch.tenant_id,
            from_member_id=None,
            to_member_id=batch.from_member_id,
            amount=remaining_to_apply,
            paid_amount=remaining_to_apply,
            description="Overpayment from settlement batch",
            created_by=batch.from_member_id,
            status="completed",
            settlement_method="manual",
            source="overpayment",
            completed_at=now,
        )
        self.session.add(credit)

    async def _log_payment_applied(
        self,
        batch: SettlementBatch,
        amount: int,
        completed_count: int,
        remaining_to_apply: int,
    ) -> None:
        """Record the payment application in the activity log."""
        await log_activity(
            self.session,
            batch.tenant_id,
            batch.created_by,
            "payment_applied",
            "settlement_batch",
            batch.id,
            {
                "paid_amount": amount,
                "total_paid": batch.paid_amount,
                "completed_count": completed_count,
                "remaining_amount": batch.total_amount,
                "overpayment": remaining_to_apply if remaining_to_apply > 0 else 0,
            },
        )
