"""Recording a payment by hand.

A payment made outside the webhook flow, applied FIFO to the member's invoice
debt. Unallocated cash is refused: every dong must belong to an invoice.
"""

import uuid

from courtpay.models.transfer import Transfer
from courtpay.services.settlements import port as settlements_port
from courtpay.shared.activity import log_activity
from courtpay.shared.idempotency import MANUAL_PAYMENT, Claim, IdempotencyService


class PaymentManualMixin:
    """Recording a payment by hand."""

    async def record_manual(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        amount: int,
        description: str | None = None,
        *,
        created_by: uuid.UUID | None = None,
        idempotency_key: str | None = None,
    ) -> Transfer:
        """
        Record a manual cash payment from a member.

        Applies the cash to the member's invoice debt using settlement batches
        (oldest creditor first). Money never enters the ledger unallocated: a
        member with nothing owed has no invoice to pay, and an amount above the
        outstanding debt is refused instead of minting credit.

        ``created_by`` is the authenticated member recording the cash (usually
        an admin). It is the audit actor; ``member_id`` is whose balance moves.

        ``idempotency_key`` is the client's per-request key: the same key
        returns the transfer the first request produced instead of consuming
        more debt.
        """
        if amount <= 0:
            raise ValueError("Payment amount must be greater than 0")

        from courtpay.models.tenant_member import TenantMember

        target = await self.db.get(TenantMember, member_id)
        if target is None or target.tenant_id != tenant_id:
            raise ValueError("Member not found in this tenant")
        if target.archived_at is not None:
            raise ValueError("Cannot record a payment for an archived member")

        actor_id = created_by or member_id
        idempotency = IdempotencyService(self.db)
        claim = await idempotency.claim(
            tenant_id=tenant_id,
            scope=MANUAL_PAYMENT,
            key=idempotency_key,
            actor_member_id=actor_id,
            target_id=member_id,
            amount=amount,
        )
        if claim is not None and claim.replayed:
            if claim.record.target_id != member_id or claim.record.amount != amount:
                raise ValueError(
                    "Idempotency key was already used for a different request"
                )
            replayed = await self._replayed_transfer(claim)
            if replayed is None:
                raise ValueError("This payment was already recorded")
            return replayed

        # Only debt an invoice created may receive cash. A pending row with no
        # cash-out behind it is an orphan (legacy data / admin tampering) and
        # must not become payable.
        pending_transfers = [
            transfer
            for transfer in await self._fetch_pending_member_transfers(
                tenant_id, member_id
            )
            if transfer.cash_out_id is not None
        ]

        if not pending_transfers:
            raise ValueError(
                "No outstanding invoice debt to apply this payment to. "
                "Record the expense as an invoice first."
            )

        outstanding = sum(t.remaining_amount for t in pending_transfers)
        if amount > outstanding:
            raise ValueError(
                f"Payment ({amount:,} VND) exceeds the outstanding debt "
                f"({outstanding:,} VND)."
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
            actor_id=actor_id,
        )

        if remaining > 0:
            # Cannot happen: the cap above rejected any unallocated amount.
            raise ValueError(
                "Payment could not be fully applied to the outstanding debt."
            )

        await idempotency.bind_result(
            claim,
            result_transfer_id=(
                first_affected_transfer.id if first_affected_transfer else None
            ),
        )

        await self._log_manual_payment(
            tenant_id,
            member_id,
            amount,
            description,
            remaining,
            first_affected_transfer,
            actor_id=actor_id,
        )
        if self.cache:
            await self.cache.clear_pattern(f"tenant:{tenant_id}:*")
        return first_affected_transfer

    async def _replayed_transfer(self, claim: Claim) -> Transfer | None:
        """The transfer the first request with this key produced."""
        result_id = claim.record.result_transfer_id
        if result_id is None:
            return None
        return await self.db.get(Transfer, result_id)

    async def _log_manual_payment(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        amount: int,
        description: str | None,
        remaining: int,
        first_affected_transfer: Transfer | None,
        *,
        actor_id: uuid.UUID,
    ) -> None:
        """Record the activity entry for a manual cash payment."""
        await log_activity(
            self.db,
            tenant_id,
            actor_id,
            "completed" if remaining == 0 else "payment_applied",
            "payment",
            first_affected_transfer.id if first_affected_transfer else None,
            {"amount": amount, "description": description, "member_id": str(member_id)},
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
        *,
        actor_id: uuid.UUID,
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
                actor_id=actor_id,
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
        *,
        actor_id: uuid.UUID,
    ) -> tuple[Transfer | None, int]:
        """Apply the remaining cash to one creditor's batch."""
        batch = await settlements_port.get_or_create_batch(
            self.db,
            tenant_id=tenant_id,
            from_member_id=member_id,
            to_member_id=creditor_id,
            created_by=actor_id,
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

        await settlements_port.apply_payment(
            self.db, batch.id, amount=payment_amount, origin="cash"
        )
        return first_affected_transfer, remaining - payment_amount
