"""Recording a payment by hand.

A payment made outside the webhook flow: the cash is spread across
the pending transfers, or left as a credit.
"""

import uuid
from courtpay.models.transfer import Transfer
from courtpay.services.settlements import port as settlements_port
from courtpay.services.transfers import port as transfers_port
from courtpay.shared.activity import log_activity


class PaymentManualMixin:
    """Recording a payment by hand."""

    async def record_manual(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        amount: int,
        description: str | None = None,
    ) -> Transfer:
        """
        Record a manual cash payment from a member.

        Applies the cash to the member's pending debts using settlement batches
        (oldest creditor first). Any excess becomes a completed top-up credit;
        any shortfall is recorded as a partial payment on the corresponding batch.
        If the member has no debts, the cash is recorded as a top-up credit.
        """
        pending_transfers = await self._fetch_pending_member_transfers(
            tenant_id, member_id
        )

        if not pending_transfers:
            return await self._create_topup_credit(
                tenant_id, member_id, amount, description
            )

        # Group by creditor in FIFO order.
        creditor_order, transfers_by_creditor = self._group_transfers_by_creditor(
            pending_transfers
        )

        first_affected_transfer, remaining = await self._apply_cash_to_creditors(
            tenant_id=tenant_id,
            member_id=member_id,
            creditor_order=creditor_order,
            transfers_by_creditor=transfers_by_creditor,
            remaining=amount,
        )

        if remaining > 0:
            credit = await self._create_topup_credit(
                tenant_id, member_id, remaining, description
            )
            if first_affected_transfer is None:
                first_affected_transfer = credit

        await self._log_manual_payment(
            tenant_id,
            member_id,
            amount,
            description,
            remaining,
            first_affected_transfer,
        )
        if self.cache:
            await self.cache.clear_pattern(f"tenant:{tenant_id}:*")
        return first_affected_transfer

    async def _log_manual_payment(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        amount: int,
        description: str | None,
        remaining: int,
        first_affected_transfer: Transfer | None,
    ) -> None:
        """Record the activity entry for a manual cash payment."""
        await log_activity(
            self.db,
            tenant_id,
            member_id,
            "completed" if remaining == 0 else "payment_applied",
            "payment",
            first_affected_transfer.id if first_affected_transfer else None,
            {"amount": amount, "description": description},
        )

    @staticmethod
    def _group_transfers_by_creditor(
        pending_transfers: list[Transfer],
    ) -> tuple[list[uuid.UUID], dict[uuid.UUID, list[Transfer]]]:
        """Group pending transfers by creditor, preserving FIFO creditor order."""
        creditor_order: list[uuid.UUID] = []
        transfers_by_creditor: dict[uuid.UUID, list[Transfer]] = {}
        for transfer in pending_transfers:
            creditor_id = transfer.to_member_id
            if creditor_id not in transfers_by_creditor:
                creditor_order.append(creditor_id)
                transfers_by_creditor[creditor_id] = []
            transfers_by_creditor[creditor_id].append(transfer)
        return creditor_order, transfers_by_creditor

    async def _apply_cash_to_creditors(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        creditor_order: list[uuid.UUID],
        transfers_by_creditor: dict[uuid.UUID, list[Transfer]],
        remaining: int,
    ) -> tuple[Transfer | None, int]:
        """Apply cash to each creditor's batch in FIFO order.

        Returns the first affected transfer and the remaining (unapplied) amount.
        """
        first_affected_transfer: Transfer | None = None

        for creditor_id in creditor_order:
            if remaining <= 0:
                break

            first_affected_transfer, remaining = await self._apply_cash_to_creditor(
                tenant_id=tenant_id,
                member_id=member_id,
                creditor_id=creditor_id,
                transfers_by_creditor=transfers_by_creditor,
                first_affected_transfer=first_affected_transfer,
                remaining=remaining,
            )

        return first_affected_transfer, remaining

    async def _apply_cash_to_creditor(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        creditor_id: uuid.UUID,
        transfers_by_creditor: dict[uuid.UUID, list[Transfer]],
        first_affected_transfer: Transfer | None,
        remaining: int,
    ) -> tuple[Transfer | None, int]:
        """Apply the remaining cash to one creditor's batch."""
        batch = await settlements_port.get_or_create_batch(
            self.db,
            tenant_id=tenant_id,
            from_member_id=member_id,
            to_member_id=creditor_id,
            created_by=member_id,
        )
        if batch.status == "paid":
            return first_affected_transfer, remaining

        # Avoid overpaying an intermediate creditor; any final excess becomes
        # a top-up credit after the loop.
        payment_amount = min(remaining, batch.total_amount)
        if payment_amount <= 0:
            return first_affected_transfer, remaining

        if first_affected_transfer is None:
            first_affected_transfer = transfers_by_creditor[creditor_id][0]

        await settlements_port.apply_payment(self.db, batch.id, amount=payment_amount)
        return first_affected_transfer, remaining - payment_amount

    async def _create_topup_credit(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        amount: int,
        description: str | None = None,
    ) -> Transfer:
        """Create a completed top-up transfer representing cash credit."""
        transfer_service = transfers_port.new_transfer_service(
            self.db, cache=self.cache
        )
        return await transfer_service.create(
            tenant_id=tenant_id,
            cash_out_id=None,
            from_id=None,
            to_id=member_id,
            amount=amount,
            description=description or "Cash credit",
            created_by=member_id,
            status="completed",
            settlement_method="manual",
            source="manual",
        )
