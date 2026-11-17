"""Netting debts into a settlement.

Turning the pairs that still owe each other money into one
settlement that clears them.
"""

import uuid

from sqlalchemy import select

from courtpay.models.settlement import SettlementBatch, settlement_batch_transfers
from courtpay.models.transfer import Transfer
from courtpay.services.members.balance import recalculate
from courtpay.shared.activity import log_activity
from courtpay.shared.locks import lock_pair
from courtpay.shared.time import now_utc


class SettlementNetMixin:
    """Netting debts into a settlement."""

    async def create_net_settlement(
        self,
        tenant_id: uuid.UUID,
        from_member_id: uuid.UUID,
        to_member_id: uuid.UUID,
        net_amount: int,
        created_by: uuid.UUID,
        bank_config_id: uuid.UUID | None = None,
    ) -> SettlementBatch:
        """Create a net settlement by completing originals and creating a synthetic transfer.

        Steps:
        1. Find all pending transfers between the pair (both directions).
        2. Mark ALL original transfers as completed.
        3. Create a new synthetic Transfer for the net amount.
        4. Create a SettlementBatch linking ONLY the synthetic transfer.

        Existing FIFO / apply_payment() needs zero changes because
        batch.total_amount == synthetic_transfer.amount always holds.
        """
        if net_amount <= 0:
            raise ValueError("Net amount must be positive")

        await lock_pair(self.session, tenant_id, from_member_id, to_member_id)

        # The caller computed this amount before we owned the pair lock. A
        # payment may have cleared one side in between; recompute the signed
        # remainder from the locked rows before touching anything.
        outstanding = await self._fresh_outstanding_transfers(
            tenant_id, from_member_id, to_member_id
        )
        actual_net = self._signed_net(outstanding, from_member_id, to_member_id)
        if actual_net == 0:
            raise ValueError("No outstanding debt remains for this pair")
        if actual_net < 0:
            raise ValueError("Debt direction changed; refresh the settlement")
        if actual_net != net_amount:
            raise ValueError("Debt amount changed; refresh the settlement")

        # A batch may exist in either direction. The opposite one is just as
        # obsolete as a pre-netting gross batch: its transfers are about to be
        # completed by this net, so leaving it pending would expose a QR for
        # debt that no longer exists.
        pending_batches = [
            batch
            for batch in (
                await self._find_pending_batch(tenant_id, from_member_id, to_member_id),
                await self._find_pending_batch(tenant_id, to_member_id, from_member_id),
            )
            if batch is not None
        ]
        net_batch = next(
            (
                batch
                for batch in pending_batches
                if batch.from_member_id == from_member_id
                and batch.total_amount == net_amount
                and len(batch.transfers) == 1
                and batch.transfers[0].source == "net_settlement"
            ),
            None,
        )
        net_ids = {t.id for t in net_batch.transfers} if net_batch else set()
        has_other_outstanding = any(
            transfer.id not in net_ids for transfer in outstanding
        )
        if net_batch is not None and not has_other_outstanding:
            for batch in pending_batches:
                if batch.id == net_batch.id:
                    continue
                self._assert_batch_unpaid(batch)
                batch.status = "cancelled"
            await self.session.flush()
            return net_batch

        for batch in pending_batches:
            self._assert_batch_unpaid(batch)
            batch.status = "cancelled"
        await self.session.flush()

        # 2. Mark all outstanding transfers, both directions, as completed.
        now = now_utc()
        for t in outstanding:
            t.status = "completed"
            t.paid_amount = t.amount
            t.completed_at = now
            prefix = (
                f"{t.description} (settled by net settlement)"
                if t.description
                else "Settled by net settlement"
            )
            t.description = prefix

        # 3. Create synthetic transfer for the net amount
        synthetic = Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_member_id=from_member_id,
            to_member_id=to_member_id,
            amount=net_amount,
            paid_amount=0,
            description="Net settlement",
            created_by=created_by,
            status="pending",
            settlement_method="manual",
            source="net_settlement",
        )
        self.session.add(synthetic)
        await self.session.flush()

        # 4. Create batch linking only the synthetic transfer
        batch = SettlementBatch(
            tenant_id=tenant_id,
            from_member_id=from_member_id,
            to_member_id=to_member_id,
            total_amount=net_amount,
            transfer_count=1,
            status="pending",
            bank_config_id=bank_config_id,
            created_by=created_by,
        )
        self.session.add(batch)
        await self.session.flush()

        await self.session.execute(
            settlement_batch_transfers.insert().values(
                settlement_batch_id=batch.id, transfer_id=synthetic.id
            )
        )
        await self.session.flush()
        await self.session.refresh(batch)

        await log_activity(
            self.session,
            tenant_id,
            created_by,
            "created",
            "settlement",
            batch.id,
            {
                "amount": net_amount,
                "netted_transfers": len(outstanding),
                "net": True,
            },
        )

        # Recalculate balances
        await recalculate(self.session, from_member_id)
        await recalculate(self.session, to_member_id)
        await self.session.flush()

        # Notify creditor
        await self._notify(
            tenant_id=tenant_id,
            member_id=to_member_id,
            type="settlement_created",
            title="Yêu cầu tất toán mới",
            message=(
                f"{batch.from_member.name} muốn tất toán "
                f"{batch.total_amount:,} VND (net settlement)"
                if batch.from_member
                else f"Tất toán {batch.total_amount:,} VND (net settlement)"
            ),
            metadata={
                "batch_id": str(batch.id),
                "amount": batch.total_amount,
                "transfer_count": batch.transfer_count,
                "from_name": getattr(batch.from_member, "name", None),
            },
        )

        return batch

    async def _fresh_outstanding_transfers(
        self,
        tenant_id: uuid.UUID,
        from_member_id: uuid.UUID,
        to_member_id: uuid.UUID,
    ) -> list[Transfer]:
        """Outstanding transfers for the pair, locked against writers."""
        stmt = (
            select(Transfer)
            .where(
                Transfer.tenant_id == tenant_id,
                Transfer.from_member_id.in_([from_member_id, to_member_id]),
                Transfer.to_member_id.in_([from_member_id, to_member_id]),
                Transfer.status.in_(["pending", "progressing", "partially_paid"]),
            )
            .order_by(Transfer.id)
            .with_for_update()
        )
        return list((await self.session.execute(stmt)).scalars().all())

    @staticmethod
    def _signed_net(
        transfers: list[Transfer],
        from_member_id: uuid.UUID,
        to_member_id: uuid.UUID,
    ) -> int:
        """Signed remaining debt for the requested direction."""
        net = 0
        for transfer in transfers:
            remaining = transfer.amount - (transfer.paid_amount or 0)
            if remaining <= 0:
                continue
            if (
                transfer.from_member_id == from_member_id
                and transfer.to_member_id == to_member_id
            ):
                net += remaining
            elif (
                transfer.from_member_id == to_member_id
                and transfer.to_member_id == from_member_id
            ):
                net -= remaining
        return net

    @staticmethod
    def _assert_batch_unpaid(batch: SettlementBatch) -> None:
        """A batch with money applied cannot be cancelled by netting."""
        if batch.paid_amount or any(t.paid_amount for t in batch.transfers):
            raise ValueError(
                "A pending settlement with payments already exists; "
                "finish or cancel it first"
            )

    async def bulk_create_net_settlements(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID | None,
        created_by: uuid.UUID,
        bank_config_id: uuid.UUID | None = None,
    ) -> list[SettlementBatch]:
        """Create net settlements for all pairwise net debts.

        Args:
            tenant_id: Tenant to process.
            member_id: If provided, only create batches where this member
                       is the debtor (self scope).
            created_by: ID of the member creating the settlements.
            bank_config_id: Optional bank config for QR generation.

        Returns:
            List of created SettlementBatch records.
        """
        from courtpay.services.debt_calculation.service import DebtCalculationService

        debt_calc = DebtCalculationService(self.session)
        net_debts = await debt_calc.get_pairwise_net_debts(tenant_id)

        batches: list[SettlementBatch] = []
        for debt in net_debts:
            if member_id is not None and debt.from_member_id != member_id:
                continue
            batch = await self.create_net_settlement(
                tenant_id=tenant_id,
                from_member_id=debt.from_member_id,
                to_member_id=debt.to_member_id,
                net_amount=debt.net_amount,
                created_by=created_by,
                bank_config_id=bank_config_id,
            )
            batches.append(batch)

        return batches

    async def _get_pending_transfers(
        self,
        tenant_id: uuid.UUID,
        from_member_id: uuid.UUID,
        to_member_id: uuid.UUID,
    ) -> list[Transfer]:
        """Get all pending/progressing/partially_paid transfers for a debt pair."""
        stmt = select(Transfer).where(
            Transfer.tenant_id == tenant_id,
            Transfer.from_member_id == from_member_id,
            Transfer.to_member_id == to_member_id,
            Transfer.status.in_(["pending", "progressing", "partially_paid"]),
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
