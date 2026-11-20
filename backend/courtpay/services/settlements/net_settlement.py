"""Netting debts into a settlement.

Turning the pairs that still owe each other money into one
settlement that clears them.
"""

import uuid

from sqlalchemy import or_, select

from courtpay.models.settlement import SettlementBatch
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
        """Offset the pair FIFO and leave only the net obligation open.

        The smaller side is consumed as a settlement against the larger side:
        its transfers become completed, and its total is applied oldest-first
        to the larger side's transfers. The larger side keeps its original
        rows — one may become ``partially_paid`` — and those remaining rows
        form the net settlement batch. No synthetic transfer is created.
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
        target = [
            t for t in outstanding if self._is_target(t, from_member_id, to_member_id)
        ]
        opposite = [
            t for t in outstanding if self._is_target(t, to_member_id, from_member_id)
        ]
        target_gross = sum(t.remaining_amount for t in target)
        opposite_gross = sum(t.remaining_amount for t in opposite)
        actual_net = target_gross - opposite_gross
        if actual_net == 0:
            raise ValueError("No outstanding debt remains for this pair")
        if actual_net < 0:
            raise ValueError("Debt direction changed; refresh the settlement")
        if actual_net != net_amount:
            raise ValueError("Debt amount changed; refresh the settlement")

        if opposite_gross == 0:
            # Nothing to offset (already netted, or only one direction exists).
            # get_or_create notifies only when it actually creates the batch.
            return await self.get_or_create_batch(
                tenant_id=tenant_id,
                from_member_id=from_member_id,
                to_member_id=to_member_id,
                created_by=created_by,
                bank_config_id=bank_config_id,
                notify=True,
            )

        # Read every pending batch without _find_pending_batch: that helper
        # cancels duplicate rows as a side effect before we have validated
        # their payment state.
        pending_batches = list(
            (
                await self.session.execute(
                    select(SettlementBatch).where(
                        SettlementBatch.tenant_id == tenant_id,
                        SettlementBatch.status == "pending",
                        or_(
                            SettlementBatch.from_member_id == from_member_id,
                            SettlementBatch.from_member_id == to_member_id,
                        ),
                        or_(
                            SettlementBatch.to_member_id == from_member_id,
                            SettlementBatch.to_member_id == to_member_id,
                        ),
                    )
                )
            )
            .scalars()
            .all()
        )
        self._cancel_pending_batches(pending_batches)
        await self.session.flush()

        now = now_utc()
        applied = opposite_gross
        # FIFO: the oldest obligation absorbs the offset first.
        for transfer in sorted(
            target,
            key=lambda t: (
                t.created_at.timestamp() if t.created_at else 0,
                str(t.id),
            ),
        ):
            if applied <= 0:
                break
            take = min(transfer.remaining_amount, applied)
            if take <= 0:
                continue
            transfer.paid_amount = (transfer.paid_amount or 0) + take
            if transfer.paid_amount >= transfer.amount:
                transfer.status = "completed"
                transfer.completed_at = now
            else:
                transfer.status = "partially_paid"
                transfer.completed_at = None
            applied -= take

        if applied != 0:
            raise ValueError("Debt amount changed; refresh the settlement")

        for transfer in opposite:
            transfer.paid_amount = transfer.amount
            transfer.status = "completed"
            transfer.completed_at = now
            transfer.description = (
                f"{transfer.description} (offset by net settlement)"
                if transfer.description
                else "Offset by net settlement"
            )

        await self.session.flush()

        batch = await self.get_or_create_batch(
            tenant_id=tenant_id,
            from_member_id=from_member_id,
            to_member_id=to_member_id,
            created_by=created_by,
            bank_config_id=bank_config_id,
            notify=False,
        )

        await log_activity(
            self.session,
            tenant_id,
            created_by,
            "created",
            "settlement",
            batch.id,
            {
                "amount": batch.total_amount,
                "offset_amount": opposite_gross,
                "netted_transfers": len(outstanding),
                "net": True,
            },
        )

        await recalculate(self.session, from_member_id)
        await recalculate(self.session, to_member_id)
        await self.session.flush()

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
                "offset_amount": opposite_gross,
                "transfer_count": batch.transfer_count,
                "from_name": getattr(batch.from_member, "name", None),
            },
        )

        self.invalidate_summary_after_commit(tenant_id)
        return batch

    async def auto_net_pair(
        self,
        tenant_id: uuid.UUID,
        from_member_id: uuid.UUID,
        to_member_id: uuid.UUID,
        created_by: uuid.UUID,
    ) -> SettlementBatch | None:
        """Net a pair automatically when a new transfer makes both sides exist.

        Called after a transfer is created. Returns ``None`` when the pair is
        one-directional (the normal case), so callers keep the ordinary
        settlement-batch/notification path.
        """
        from courtpay.services.debt_calculation.service import (
            DebtCalculationService,
        )

        rows = (
            await self.session.execute(
                select(Transfer.from_member_id, Transfer.to_member_id)
                .where(
                    Transfer.tenant_id == tenant_id,
                    Transfer.from_member_id.in_([from_member_id, to_member_id]),
                    Transfer.to_member_id.in_([from_member_id, to_member_id]),
                    Transfer.status.in_(["pending", "progressing", "partially_paid"]),
                )
                .distinct()
            )
        ).all()
        directions = {(row[0], row[1]) for row in rows}
        if not (
            (from_member_id, to_member_id) in directions
            and (to_member_id, from_member_id) in directions
        ):
            return None

        pair = next(
            (
                debt
                for debt in await DebtCalculationService(
                    self.session
                ).get_pairwise_net_debts(tenant_id)
                if {debt.from_member_id, debt.to_member_id}
                == {from_member_id, to_member_id}
            ),
            None,
        )
        if pair is None:
            return None

        try:
            async with self.session.begin_nested():
                return await self.create_net_settlement(
                    tenant_id=tenant_id,
                    from_member_id=pair.from_member_id,
                    to_member_id=pair.to_member_id,
                    net_amount=pair.net_amount,
                    created_by=created_by,
                )
        except ValueError:
            # A payment or another writer changed the pair after the read;
            # the savepoint discarded any partial writes, so the normal path
            # can continue without committing an aborted netting attempt.
            return None

    @staticmethod
    def _is_target(
        transfer: Transfer, from_member_id: uuid.UUID, to_member_id: uuid.UUID
    ) -> bool:
        return (
            transfer.from_member_id == from_member_id
            and transfer.to_member_id == to_member_id
        )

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

    def _cancel_pending_batches(
        self,
        batches: list[SettlementBatch],
        *,
        keep_id: uuid.UUID | None = None,
    ) -> None:
        """Validate every batch before mutating any of them."""
        stale = [batch for batch in batches if batch.id != keep_id]
        for batch in stale:
            self._assert_batch_unpaid(batch)
        for batch in stale:
            batch.status = "cancelled"

    @staticmethod
    def _assert_batch_unpaid(batch: SettlementBatch) -> None:
        """A batch with cash applied cannot be cancelled by netting.

        ``Transfer.paid_amount`` can be funded by an earlier FIFO offset, not
        by cash. Only the batch's own paid amount proves money moved; an
        offset-funded partial row must remain eligible for the next offset.
        """
        if batch.paid_amount:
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
