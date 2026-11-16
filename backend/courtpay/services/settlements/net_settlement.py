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
        actual_net = await self._fresh_signed_net(
            tenant_id, from_member_id, to_member_id
        )
        if actual_net == 0:
            raise ValueError("No outstanding debt remains for this pair")
        if actual_net < 0:
            raise ValueError("Debt direction changed; refresh the settlement")
        if actual_net != net_amount:
            raise ValueError("Debt amount changed; refresh the settlement")

        existing = await self._find_pending_batch(
            tenant_id, from_member_id, to_member_id
        )
        if existing is not None:
            linked = list(existing.transfers)
            already_netted = (
                existing.total_amount == net_amount
                and len(linked) == 1
                and linked[0].source == "net_settlement"
            )
            if already_netted:
                return existing
            if existing.paid_amount or any(t.paid_amount for t in linked):
                raise ValueError(
                    "A pending settlement with payments already exists; "
                    "finish or cancel it first"
                )
            # The pre-netting batch is stale; replace it with the net one.
            existing.status = "cancelled"
            await self.session.flush()

        # 1. Find all original pending/progressing/partially_paid transfers between the pair (both directions)
        stmt = select(Transfer).where(
            Transfer.tenant_id == tenant_id,
            Transfer.from_member_id.in_([from_member_id, to_member_id]),
            Transfer.to_member_id.in_([from_member_id, to_member_id]),
            Transfer.status.in_(["pending", "progressing", "partially_paid"]),
        )
        result = await self.session.execute(stmt)
        original_transfers = result.scalars().all()

        # 2. Mark all original transfers as completed
        now = now_utc()
        for t in original_transfers:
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
                "netted_transfers": len(original_transfers),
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

    async def _fresh_signed_net(
        self,
        tenant_id: uuid.UUID,
        from_member_id: uuid.UUID,
        to_member_id: uuid.UUID,
    ) -> int:
        """Signed remaining debt for the requested direction, under the lock.

        Positive means ``from`` owes ``to``; negative means the pair has
        flipped. ``paid_amount`` is subtracted so a partial payment narrows
        the net instead of being discarded.
        """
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
        rows = (await self.session.execute(stmt)).scalars().all()
        net = 0
        for transfer in rows:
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
