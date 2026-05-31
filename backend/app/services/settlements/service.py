"""Settlement service - batch debt settlement between members.

Provides idempotent batch creation, webhook/manual completion, and cancellation.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, or_, select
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
        """Get or create/update a pending settlement batch for a debt pair.

        Never cancels - always updates in place:
        - Existing batch: add new transfers, unlink completed ones, recalculate totals
        - No batch: create new
        - No debts: raise ValueError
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
            # Update existing batch in place - never cancel
            # Get current linked transfer IDs
            linked_ids = {t.id for t in existing.transfers}

            # Add new transfers (in snapshot but not linked)
            new_transfer_ids = current_ids - linked_ids
            for transfer_id in new_transfer_ids:
                await self.session.execute(
                    settlement_batch_transfers.insert().values(
                        settlement_batch_id=existing.id, transfer_id=transfer_id
                    )
                )

            # Unlink completed transfers (linked but status is now "completed" from FIFO)
            # Filter to get only transfers that are still linked but have completed status
            completed_transfer_ids = [
                t.id for t in existing.transfers if t.status == "completed"
            ]
            for transfer_id in completed_transfer_ids:
                await self.session.execute(
                    settlement_batch_transfers.delete().where(
                        settlement_batch_transfers.c.settlement_batch_id == existing.id,
                        settlement_batch_transfers.c.transfer_id == transfer_id,
                    )
                )

            # Re-sum remaining linked pending transfers
            await self.session.refresh(existing)
            remaining_transfers = [
                t for t in existing.transfers if t.status in ("pending", "progressing")
            ]
            existing.total_amount = sum(t.amount for t in remaining_transfers)
            existing.transfer_count = len(remaining_transfers)

            await self.session.flush()
            await self.session.refresh(existing)
            return existing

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

    async def list_batches(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID | None = None,
        status: str | None = None,
    ) -> list[SettlementBatch]:
        """List settlement batches for a tenant with optional filters.

        Args:
            tenant_id: Tenant to list batches for
            member_id: Optional filter — batches where member is from or to
            status: Optional filter — batch status (pending, paid, cancelled)

        Returns:
            List of batches ordered by created_at descending
        """
        query = select(SettlementBatch).where(SettlementBatch.tenant_id == tenant_id)
        if member_id:
            query = query.where(
                or_(
                    SettlementBatch.from_member_id == member_id,
                    SettlementBatch.to_member_id == member_id,
                )
            )
        if status:
            query = query.where(SettlementBatch.status == status)
        query = query.order_by(SettlementBatch.created_at.desc())
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def apply_payment(self, batch_id: uuid.UUID, amount: int) -> SettlementBatch:
        """Apply partial payment to a settlement batch using FIFO transfer completion.

        Completes transfers in order of creation (FIFO). Updates paid_amount and remaining totals.
        Marks batch as "paid" when all transfers are completed.

        Args:
            batch_id: The settlement batch ID
            amount: Payment amount to apply (in VND)

        Returns:
            Updated settlement batch

        Raises:
            ValueError: If batch not found, not pending, already paid, or cancelled
        """
        batch = await self.session.get(SettlementBatch, batch_id)
        if batch is None:
            raise ValueError("Batch not found")

        if batch.status != "pending":
            raise ValueError(
                f"Cannot apply payment to batch with status: {batch.status}"
            )

        # Ensure fresh relationship data
        await self.session.refresh(batch, ["transfers"])

        # Update paid amount (cumulative)
        batch.paid_amount += amount
        now = datetime.now(UTC)

        # Sort linked transfers by created_at (FIFO)
        sorted_transfers = sorted(
            [t for t in batch.transfers if t.status in ("pending", "progressing")],
            key=lambda t: t.created_at or datetime.min,
        )

        # Determine which transfers are now fully covered by cumulative paid_amount
        cumulative_threshold = batch.paid_amount
        completed_transfer_ids = []
        cumulative_sum = 0

        for transfer in sorted_transfers:
            cumulative_sum += transfer.amount
            if cumulative_sum <= cumulative_threshold:
                # This transfer is fully covered
                transfer.status = "completed"
                transfer.completed_at = now
                completed_transfer_ids.append(transfer.id)
            else:
                # Not enough cumulative amount to cover this transfer
                break

        # Unlink completed transfers from batch
        if completed_transfer_ids:
            for transfer_id in completed_transfer_ids:
                await self.session.execute(
                    settlement_batch_transfers.delete().where(
                        settlement_batch_transfers.c.settlement_batch_id == batch.id,
                        settlement_batch_transfers.c.transfer_id == transfer_id,
                    )
                )

        # Check if all original debts are fully covered
        total_debt = sum(t.amount for t in sorted_transfers)
        if batch.paid_amount >= total_debt:
            # All transfers are covered - force complete any remaining pending ones
            for transfer in batch.transfers:
                if transfer.status in ("pending", "progressing"):
                    transfer.status = "completed"
                    transfer.completed_at = now
                    await self.session.execute(
                        settlement_batch_transfers.delete().where(
                            settlement_batch_transfers.c.settlement_batch_id
                            == batch.id,
                            settlement_batch_transfers.c.transfer_id == transfer.id,
                        )
                    )

            # Mark batch as paid
            batch.status = "paid"
            batch.paid_at = now
            batch.total_amount = 0
            batch.transfer_count = 0
        else:
            # Re-calculate remaining totals from transfers still in sorted_transfers but not completed
            remaining_transfers = [
                t for t in sorted_transfers if t.status in ("pending", "progressing")
            ]
            batch.total_amount = sum(t.amount for t in remaining_transfers)
            batch.transfer_count = len(remaining_transfers)

        await self.session.flush()

        # Recalculate balances for both members
        await recalculate(self.session, batch.from_member_id)
        await recalculate(self.session, batch.to_member_id)
        await self.session.flush()

        # Activity log
        completed_count = len(completed_transfer_ids)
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
            },
        )

        await self.session.refresh(batch)
        return batch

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

        # 1. Find all original pending transfers between the pair (both directions)
        stmt = select(Transfer).where(
            Transfer.tenant_id == tenant_id,
            Transfer.from_member_id.in_([from_member_id, to_member_id]),
            Transfer.to_member_id.in_([from_member_id, to_member_id]),
            Transfer.status.in_(["pending", "progressing"]),
        )
        result = await self.session.execute(stmt)
        original_transfers = result.scalars().all()

        # 2. Mark all original transfers as completed
        now = datetime.now(UTC)
        for t in original_transfers:
            t.status = "completed"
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
            metadata={"batch_id": str(batch.id)},
        )

        return batch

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
        from app.services.debt_calculation import DebtCalculationService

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
