"""Settlement service - batch debt settlement between members.

Provides idempotent batch creation, webhook/manual completion, and cancellation.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.settlement import SettlementBatch, settlement_batch_transfers
from app.models.transfer import Transfer
from app.services.members.balance import recalculate
from app.services.notifications.in_app import InAppChannel
from app.services.notifications.service import NotificationService
from app.shared.activity import log_activity


class SettlementService:
    """Service for managing batch debt settlements."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_debt_pairs(
        self, tenant_id: uuid.UUID, member_id: uuid.UUID
    ) -> list[dict]:
        """Get aggregated debts grouped by creditor for a member.

        Returns list of dicts with: to_member_id, to_member_name, total_amount, transfer_count.
        Only includes pending and progressing transfers where member is the debtor.
        Excludes topup transfers (from_member_id IS NULL).
        """
        stmt = (
            select(
                Transfer.to_member_id,
                func.coalesce(func.sum(Transfer.amount), 0).label("total_amount"),
                func.count().label("transfer_count"),
            )
            .where(
                Transfer.tenant_id == tenant_id,
                Transfer.from_member_id == member_id,
                Transfer.status.in_(["pending", "progressing"]),
            )
            .group_by(Transfer.to_member_id)
        )
        result = await self.session.execute(stmt)
        rows = result.all()

        pairs: list[dict] = []
        for row in rows:
            # Fetch member name
            from app.models.tenant_member import TenantMember

            member = await self.session.get(TenantMember, row.to_member_id)
            pairs.append(
                {
                    "to_member_id": row.to_member_id,
                    "to_member_name": member.name if member else "Unknown",
                    "total_amount": row.total_amount,
                    "transfer_count": row.transfer_count,
                }
            )
        return pairs

    async def get_or_create_batch(
        self,
        tenant_id: uuid.UUID,
        from_member_id: uuid.UUID,
        to_member_id: uuid.UUID,
        created_by: uuid.UUID,
        bank_config_id: uuid.UUID | None = None,
    ) -> SettlementBatch:
        """Get or create a pending settlement batch for a debt pair.

        Idempotent:
        - No pending batch + same debts -> return existing
        - No pending batch + debts changed -> cancel old, create new
        - No pending batch -> create new
        - No debts -> raise ValueError
        """
        # Snapshot current debts
        current_transfers = await self._get_pending_transfers(
            tenant_id, from_member_id, to_member_id
        )
        if not current_transfers:
            raise ValueError("No pending debts to settle")

        current_total = sum(t.amount for t in current_transfers)
        current_ids = {t.id for t in current_transfers}

        # Check for existing pending batch
        existing = await self._find_pending_batch(
            tenant_id, from_member_id, to_member_id
        )

        if existing is not None:
            linked_ids = {t.id for t in existing.transfers}
            if linked_ids == current_ids and existing.total_amount == current_total:
                return existing
            # Debts changed: cancel old, create new
            existing.status = "cancelled"
            await self.session.flush()

        # Create new batch with concurrent-create protection
        batch = SettlementBatch(
            tenant_id=tenant_id,
            from_member_id=from_member_id,
            to_member_id=to_member_id,
            total_amount=current_total,
            transfer_count=len(current_transfers),
            status="pending",
            bank_config_id=bank_config_id,
            created_by=created_by,
        )
        self.session.add(batch)
        try:
            await self.session.flush()
        except IntegrityError:
            # Concurrent request won the partial unique index race
            await self.session.rollback()
            winner = await self._find_pending_batch(
                tenant_id, from_member_id, to_member_id
            )
            if winner is not None:
                return winner
            raise

        # Link transfers
        for t in current_transfers:
            await self.session.execute(
                settlement_batch_transfers.insert().values(
                    settlement_batch_id=batch.id, transfer_id=t.id
                )
            )
        await self.session.flush()

        # Refresh to load relationship
        await self.session.refresh(batch)

        # Notify creditor that a settlement was created
        await self._notify(
            tenant_id=tenant_id,
            member_id=to_member_id,
            type="settlement_created",
            title="Yêu cầu tất toán mới",
            message=(
                f"{batch.from_member.name} muốn tất toán "
                f"{batch.total_amount:,} VND ({batch.transfer_count} khoản)"
                if batch.from_member
                else f"Tất toán {batch.total_amount:,} VND ({batch.transfer_count} khoản)"
            ),
            metadata={"batch_id": str(batch.id)},
        )

        return batch

    async def complete_batch(
        self,
        batch_id: uuid.UUID,
        paid_amount: int,
    ) -> SettlementBatch:
        """Complete a batch by marking all linked transfers as completed.

        Idempotent: if already paid, returns as-is.
        Verifies paid_amount matches batch total_amount.
        Skips transfers that were already individually settled.
        """
        batch = await self.session.get(SettlementBatch, batch_id)
        if batch is None:
            raise ValueError("Batch not found")

        # Idempotent: already paid
        if batch.status == "paid":
            return batch

        if batch.status != "pending":
            raise ValueError(f"Cannot complete batch with status: {batch.status}")

        # Verify amount
        if paid_amount != batch.total_amount:
            raise ValueError(
                f"Amount mismatch: expected {batch.total_amount}, got {paid_amount}"
            )

        # Complete all linked transfers
        completed_count = 0
        now = datetime.now(UTC)
        for t in batch.transfers:
            if t.status == "completed":
                continue  # Skip already settled
            if t.status not in ("pending", "progressing"):
                continue  # Skip cancelled etc.
            t.status = "completed"
            t.completed_at = now
            completed_count += 1

        batch.status = "paid"
        batch.paid_at = now
        await self.session.flush()

        # Recalculate balances for both members
        await recalculate(self.session, batch.from_member_id)
        await recalculate(self.session, batch.to_member_id)
        await self.session.flush()

        # Activity log
        await log_activity(
            self.session,
            batch.tenant_id,
            batch.created_by,
            "completed",
            "settlement_batch",
            batch.id,
            {
                "total_amount": batch.total_amount,
                "transfer_count": batch.transfer_count,
                "completed_count": completed_count,
            },
        )

        # Notify debtor that settlement was confirmed
        await self._notify(
            tenant_id=batch.tenant_id,
            member_id=batch.from_member_id,
            type="settlement_confirmed",
            title="Tất toán đã xác nhận",
            message=(
                f"{batch.to_member.name} đã xác nhận tất toán "
                f"{batch.total_amount:,} VND ({completed_count} khoản)"
                if batch.to_member
                else f"Tất toán {batch.total_amount:,} VND đã xác nhận ({completed_count} khoản)"
            ),
            metadata={"batch_id": str(batch.id)},
        )

        await self.session.refresh(batch)
        return batch

    async def cancel_batch(self, batch_id: uuid.UUID) -> SettlementBatch:
        """Cancel a pending batch."""
        batch = await self.session.get(SettlementBatch, batch_id)
        if batch is None:
            raise ValueError("Batch not found")

        if batch.status != "pending":
            raise ValueError(f"Cannot cancel batch with status: {batch.status}")

        batch.status = "cancelled"
        await self.session.flush()

        await log_activity(
            self.session,
            batch.tenant_id,
            batch.created_by,
            "cancelled",
            "settlement_batch",
            batch.id,
        )

        await self.session.refresh(batch)
        return batch

    async def _get_pending_transfers(
        self,
        tenant_id: uuid.UUID,
        from_member_id: uuid.UUID,
        to_member_id: uuid.UUID,
    ) -> list[Transfer]:
        """Get all pending/progressing transfers for a debt pair."""
        stmt = select(Transfer).where(
            Transfer.tenant_id == tenant_id,
            Transfer.from_member_id == from_member_id,
            Transfer.to_member_id == to_member_id,
            Transfer.status.in_(["pending", "progressing"]),
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def _find_pending_batch(
        self,
        tenant_id: uuid.UUID,
        from_member_id: uuid.UUID,
        to_member_id: uuid.UUID,
    ) -> SettlementBatch | None:
        """Find existing pending batch for a debt pair."""
        stmt = select(SettlementBatch).where(
            SettlementBatch.tenant_id == tenant_id,
            SettlementBatch.from_member_id == from_member_id,
            SettlementBatch.to_member_id == to_member_id,
            SettlementBatch.status == "pending",
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def _notify(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        type: str,
        title: str,
        message: str,
        metadata: dict | None = None,
    ) -> None:
        """Send an in-app notification to a member."""
        channel = InAppChannel(self.session)
        service = NotificationService(channel)
        await service.create(
            tenant_id=tenant_id,
            member_id=member_id,
            type=type,
            title=title,
            message=message,
            notif_metadata=metadata,
        )
