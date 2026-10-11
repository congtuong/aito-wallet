"""Settlement service - batch debt settlement between members.

Provides idempotent batch creation, webhook/manual completion, and cancellation.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.settlement import SettlementBatch, settlement_batch_transfers
from app.shared.time import now_utc
from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer
from app.services.members.balance import recalculate
from app.services.notifications.outbox import NotificationOutbox
from app.shared.activity import log_activity
from app.tasks.queue import TaskQueue


class SettlementService:
    """Service for managing batch debt settlements."""

    def __init__(self, session: AsyncSession, queue: TaskQueue | None = None):
        self.session = session
        self.queue = queue

    async def _fetch_pairs_with_transfers(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        direction: str,
    ) -> list[dict]:
        """Aggregate transfers by counterparty for one side of a member's debts.

        direction='owed' → member is debtor (Transfer.from_member_id == member_id)
        direction='owed_by' → member is creditor (Transfer.to_member_id == member_id)

        Returns list of dicts with: counterparty_id, counterparty_name, totals,
        and the underlying transfers.
        """
        if direction == "owed":
            counterparty_col = Transfer.to_member_id
            member_filter = Transfer.from_member_id == member_id
        else:
            counterparty_col = Transfer.from_member_id
            member_filter = Transfer.to_member_id == member_id

        stmt = (
            select(Transfer)
            .where(
                Transfer.tenant_id == tenant_id,
                member_filter,
                Transfer.from_member_id.isnot(None),
                Transfer.status.in_(["pending", "progressing", "partially_paid"]),
            )
            .order_by(Transfer.created_at.desc())
        )
        rows = (await self.session.execute(stmt)).scalars().all()

        grouped: dict[uuid.UUID, list[Transfer]] = {}
        for t in rows:
            cp_id = getattr(t, counterparty_col.key)
            grouped.setdefault(cp_id, []).append(t)

        from app.models.tenant_member import TenantMember

        pairs: list[dict] = []
        for cp_id, transfers in grouped.items():
            member = await self.session.get(TenantMember, cp_id)
            transfers_data = [
                {
                    "id": t.id,
                    "amount": t.amount,
                    "paid_amount": t.paid_amount,
                    "remaining_amount": t.amount - t.paid_amount,
                    "description": t.description,
                    "status": t.status,
                    "created_at": t.created_at,
                }
                for t in transfers
            ]
            total = sum(t.amount for t in transfers)
            paid = sum(t.paid_amount for t in transfers)
            pairs.append(
                {
                    "counterparty_id": cp_id,
                    "counterparty_name": member.name if member else "Unknown",
                    "total_amount": total,
                    "paid_amount": paid,
                    "remaining_amount": total - paid,
                    "transfer_count": len(transfers),
                    "transfers": transfers_data,
                }
            )
        # Sort by remaining desc so biggest debts surface first
        pairs.sort(key=lambda p: p["remaining_amount"], reverse=True)
        return pairs

    async def get_credit_pairs(
        self, tenant_id: uuid.UUID, member_id: uuid.UUID
    ) -> list[dict]:
        """Get aggregated debts grouped by debtor where this member is the creditor."""
        return await self._fetch_pairs_with_transfers(
            tenant_id, member_id, direction="owed_by"
        )

    async def get_debt_pairs(
        self, tenant_id: uuid.UUID, member_id: uuid.UUID
    ) -> list[dict]:
        """Get aggregated debts grouped by creditor for a member.

        Returns list of dicts with: to_member_id, to_member_name, total_amount,
        paid_amount, remaining_amount, transfer_count, transfers. Includes
        pending, progressing, and partially_paid transfers where the member is
        the debtor. Excludes topup transfers (from_member_id IS NULL).
        """
        raw = await self._fetch_pairs_with_transfers(
            tenant_id, member_id, direction="owed"
        )
        # Re-key to legacy shape used by the existing /debt-pairs endpoint and
        # by the response converter in the router.
        return [
            {
                "to_member_id": p["counterparty_id"],
                "to_member_name": p["counterparty_name"],
                "total_amount": p["total_amount"],
                "paid_amount": p["paid_amount"],
                "remaining_amount": p["remaining_amount"],
                "transfer_count": p["transfer_count"],
                "transfers": p["transfers"],
            }
            for p in raw
        ]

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

        current_total = sum(t.remaining_amount for t in current_transfers)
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

            # Re-sum remaining linked pending/partially_paid transfers
            await self.session.refresh(existing)
            remaining_transfers = [
                t
                for t in existing.transfers
                if t.status in ("pending", "progressing", "partially_paid")
            ]
            existing.total_amount = sum(t.remaining_amount for t in remaining_transfers)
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
        Supports overpayment (excess becomes a completed top-up credit to the payer)
        and underpayment (delegates to apply_payment for partial progress).
        """
        batch = await self.session.get(SettlementBatch, batch_id)
        if batch is None:
            raise ValueError("Batch not found")

        # Idempotent: already paid
        if batch.status == "paid":
            return batch

        if batch.status != "pending":
            raise ValueError(f"Cannot complete batch with status: {batch.status}")

        # Underpayment: treat as a partial payment application.
        if paid_amount < batch.total_amount:
            return await self.apply_payment(batch_id, paid_amount)

        now = now_utc()
        completed_count = 0
        for t in batch.transfers:
            if t.status == "completed":
                continue
            if t.status not in ("pending", "progressing", "partially_paid"):
                continue
            t.status = "completed"
            t.paid_amount = t.amount
            t.completed_at = now
            completed_count += 1

        # Overpayment: create a completed top-up credit for the excess.
        overpayment = paid_amount - batch.total_amount
        if overpayment > 0:
            credit = Transfer(
                tenant_id=batch.tenant_id,
                from_member_id=None,
                to_member_id=batch.from_member_id,
                amount=overpayment,
                paid_amount=overpayment,
                description="Overpayment from settlement batch",
                created_by=batch.from_member_id,
                status="completed",
                settlement_method="manual",
                source="overpayment",
                completed_at=now,
            )
            self.session.add(credit)

        batch.status = "paid"
        batch.paid_at = now
        batch.paid_amount = paid_amount
        batch.total_amount = 0
        batch.transfer_count = 0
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
                "overpayment": overpayment if overpayment > 0 else 0,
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
                f"{paid_amount:,} VND ({completed_count} khoản)"
                if batch.to_member
                else f"Tất toán {paid_amount:,} VND đã xác nhận ({completed_count} khoản)"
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
        """Apply a payment to a settlement batch using FIFO transfer completion.

        Supports partial payments (marks the last transfer as partially_paid),
        exact payments, and overpayments (excess becomes a completed top-up credit
        to the payer).

        Args:
            batch_id: The settlement batch ID
            amount: Payment amount to apply (in VND)

        Returns:
            Updated settlement batch
        """
        if amount <= 0:
            raise ValueError("Payment amount must be greater than zero")

        batch = await self.session.get(SettlementBatch, batch_id)
        if batch is None:
            raise ValueError("Batch not found")

        if batch.status != "pending":
            raise ValueError(
                f"Cannot apply payment to batch with status: {batch.status}"
            )

        # Ensure fresh relationship data
        await self.session.refresh(batch, ["transfers"])

        batch.paid_amount += amount
        now = now_utc()

        # Sort linked transfers by created_at (FIFO); include partially_paid ones
        sorted_transfers = sorted(
            [
                t
                for t in batch.transfers
                if t.status in ("pending", "progressing", "partially_paid")
            ],
            key=lambda t: t.created_at or datetime.min,
        )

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

        # Unlink fully completed transfers
        for transfer_id in completed_transfer_ids:
            await self.session.execute(
                settlement_batch_transfers.delete().where(
                    settlement_batch_transfers.c.settlement_batch_id == batch.id,
                    settlement_batch_transfers.c.transfer_id == transfer_id,
                )
            )

        # Overpayment: create a completed top-up credit for the excess
        if remaining_to_apply > 0:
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

        # Determine remaining linked transfers
        remaining_linked = [
            t
            for t in batch.transfers
            if t.status in ("pending", "progressing", "partially_paid")
        ]

        if not remaining_linked:
            batch.status = "paid"
            batch.paid_at = now
            batch.total_amount = 0
            batch.transfer_count = 0
        else:
            batch.total_amount = sum(t.remaining_amount for t in remaining_linked)
            batch.transfer_count = len(remaining_linked)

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
                "overpayment": remaining_to_apply if remaining_to_apply > 0 else 0,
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
        """Get all pending/progressing/partially_paid transfers for a debt pair."""
        stmt = select(Transfer).where(
            Transfer.tenant_id == tenant_id,
            Transfer.from_member_id == from_member_id,
            Transfer.to_member_id == to_member_id,
            Transfer.status.in_(["pending", "progressing", "partially_paid"]),
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def _find_pending_batch(
        self,
        tenant_id: uuid.UUID,
        from_member_id: uuid.UUID,
        to_member_id: uuid.UUID,
    ) -> SettlementBatch | None:
        """Find existing pending batch for a debt pair.

        Defensive: a partial unique index should guarantee at most one
        pending batch per (tenant, from, to) pair, but legacy data may
        contain duplicates. Pick the oldest (first-created) pending batch
        and silently cancel the rest so future queries stay clean.
        """
        stmt = (
            select(SettlementBatch)
            .where(
                SettlementBatch.tenant_id == tenant_id,
                SettlementBatch.from_member_id == from_member_id,
                SettlementBatch.to_member_id == to_member_id,
                SettlementBatch.status == "pending",
            )
            .order_by(SettlementBatch.created_at.asc())
        )
        result = await self.session.execute(stmt)
        batches = list(result.scalars().all())
        if not batches:
            return None

        keeper = batches[0]
        for stale in batches[1:]:
            stale.status = "cancelled"
        if len(batches) > 1:
            await self.session.flush()
        return keeper

    async def _notify(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        type: str,
        title: str,
        message: str,
        metadata: dict | None = None,
    ) -> None:
        """Enqueue a notification through the outbox."""
        await NotificationOutbox(self.session).enqueue(
            tenant_id=tenant_id,
            member_id=member_id,
            type=type,
            title=title,
            message=message,
            notif_metadata=metadata,
            channels=("in_app", "telegram", "email"),
        )

    async def get_batch_for_tenant(
        self, batch_id: uuid.UUID, tenant_id: uuid.UUID
    ) -> SettlementBatch | None:
        """Fetch a batch by id, scoped to a tenant. Returns None if missing."""
        batch = await self.session.get(SettlementBatch, batch_id)
        if batch is None or batch.tenant_id != tenant_id:
            return None
        return batch

    async def get_batch_with_members(
        self, batch_id: uuid.UUID, tenant_id: uuid.UUID
    ) -> tuple[SettlementBatch, TenantMember | None, TenantMember | None] | None:
        """Fetch a batch + its from/to members, tenant-scoped. None if missing."""
        batch = await self.get_batch_for_tenant(batch_id, tenant_id)
        if batch is None:
            return None
        from_member = await self.session.get(TenantMember, batch.from_member_id)
        to_member = await self.session.get(TenantMember, batch.to_member_id)
        return batch, from_member, to_member

    async def list_batches_with_member_names(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID | None,
        status: str | None = None,
    ) -> list[tuple[SettlementBatch, str, str]]:
        """List batches with from/to member names hydrated in one query pass.

        Returns tuples of ``(batch, from_member_name, to_member_name)``.
        Empty strings when member is missing.
        """
        batches = await self.list_batches(tenant_id, member_id=member_id, status=status)
        if not batches:
            return []
        member_ids = {b.from_member_id for b in batches} | {
            b.to_member_id for b in batches
        }
        stmt = select(TenantMember.id, TenantMember.name).where(
            TenantMember.id.in_(member_ids)
        )
        name_map = {row[0]: row[1] for row in (await self.session.execute(stmt)).all()}
        return [
            (
                batch,
                name_map.get(batch.from_member_id, ""),
                name_map.get(batch.to_member_id, ""),
            )
            for batch in batches
        ]

    async def generate_qr(
        self, batch: SettlementBatch
    ) -> tuple[str | None, dict | None]:
        """Generate a VietQR EMV payload + bank details for a settlement batch.

        Fallback chain: explicit bank_config_id → tenant default → creditor's
        user bank fields → any tenant config.
        """
        from app.models.bank_config import BankConfig
        from app.models.user import User

        bank_bin: str | None = None
        bank_account_number: str | None = None
        bank_account_name: str | None = None

        if batch.bank_config_id:
            config = await self.session.get(BankConfig, batch.bank_config_id)
            if config:
                bank_bin = config.bank_bin
                bank_account_number = config.bank_account_number
                bank_account_name = config.bank_account_name

        if not bank_bin:
            stmt = select(BankConfig).where(
                BankConfig.tenant_id == batch.tenant_id,
                BankConfig.is_default.is_(True),
            )
            config = (await self.session.execute(stmt)).scalar_one_or_none()
            if config:
                bank_bin = config.bank_bin
                bank_account_number = config.bank_account_number
                bank_account_name = config.bank_account_name

        if not bank_bin:
            from app.models.tenant_member import TenantMember

            member = await self.session.get(TenantMember, batch.to_member_id)
            if member and member.user_id:
                user = await self.session.get(User, member.user_id)
                if user and all(
                    [user.bank_bin, user.bank_account_number, user.bank_account_name]
                ):
                    bank_bin = user.bank_bin
                    bank_account_number = user.bank_account_number
                    bank_account_name = user.bank_account_name

        if not bank_bin:
            stmt = (
                select(BankConfig)
                .where(BankConfig.tenant_id == batch.tenant_id)
                .limit(1)
            )
            config = (await self.session.execute(stmt)).scalar_one_or_none()
            if config:
                bank_bin = config.bank_bin
                bank_account_number = config.bank_account_number
                bank_account_name = config.bank_account_name

        if not bank_bin:
            return None, None

        remaining_amount = sum(
            t.remaining_amount
            for t in (batch.transfers or [])
            if t.status in ("pending", "progressing", "partially_paid")
        )
        if remaining_amount <= 0:
            return None, None

        # Late import — build_bank_qr_payload pulls in cryptography optionally.
        from app.services.payments.bankqr import build_bank_qr_payload

        transfer_content = f"STL{batch.id.hex.upper()}"
        qr_payload = build_bank_qr_payload(
            bank_bin,
            bank_account_number,
            remaining_amount,
            transfer_content,
            bank_account_name=bank_account_name,
        )
        bank_details = {
            "bank_bin": bank_bin,
            "bank_account_number": bank_account_number,
            "bank_account_name": bank_account_name,
        }
        return qr_payload, bank_details
