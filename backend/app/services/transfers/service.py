from __future__ import annotations
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer
from app.services.members.balance import recalculate
from app.shared.repository import SQLAlchemyRepository
from app.shared.activity import log_activity
from app.tasks.queue import TaskQueue
from app.services.cache.service import CacheService


class TransferService:
    """Service for managing money transfers between members."""

    def __init__(
        self,
        session: AsyncSession,
        queue: TaskQueue | None = None,
        cache: CacheService | None = None,
    ):
        self.session = session
        self.repo = SQLAlchemyRepository(Transfer, session)
        self.queue = queue
        self.cache = cache

    async def create(
        self,
        tenant_id: uuid.UUID,
        cash_out_id: uuid.UUID | None,
        from_id: uuid.UUID | None,
        to_id: uuid.UUID,
        amount: int,
        description: str | None = None,
        created_by: uuid.UUID | None = None,
        status: str = "completed",
        settlement_method: str = "manual",
        source: str = "manual",
        settled_by_webhook_id: uuid.UUID | None = None,
        split_id: uuid.UUID | None = None,
        recalculate_balances: bool = True,
    ) -> Transfer:
        """
        Create a new transfer between members.

        Updates both members' balances to reflect the transfer.
        - Sender gets credit (+amount) for sending money
        - Receiver gets debit (-amount) for receiving money

        When from_id is None, this is a topup transfer (no sender).

        Args:
            tenant_id: Tenant UUID
            from_id: Sender member UUID (None for topups)
            to_id: Receiver member UUID
            amount: Amount to transfer
            description: Optional description
            created_by: Member UUID who created the transfer (required when from_id is None)

        Returns:
            Created Transfer instance

        Raises:
            ValueError: If from_id == to_id (cannot transfer to oneself)
            ValueError: If from_id is None and created_by is None
        """
        if from_id is not None and from_id == to_id:
            raise ValueError("Cannot transfer to oneself")

        if from_id is None and created_by is None:
            raise ValueError("created_by is required when from_id is None")

        if status not in {
            "pending",
            "progressing",
            "partially_paid",
            "completed",
            "cancelled",
            "expired",
        }:
            raise ValueError(f"Invalid transfer status: {status}")

        completed_at = datetime.now(UTC) if status == "completed" else None
        transfer = Transfer(
            tenant_id=tenant_id,
            cash_out_id=cash_out_id,
            from_member_id=from_id,
            to_member_id=to_id,
            amount=amount,
            paid_amount=amount if status == "completed" else 0,
            description=description,
            created_by=created_by or from_id,
            status=status,
            settlement_method=settlement_method,
            source=source,
            completed_at=completed_at,
            settled_by_webhook_id=settled_by_webhook_id,
            split_id=split_id,
        )
        self.session.add(transfer)
        await self.session.flush()

        if recalculate_balances:
            if status == "pending":
                if from_id is not None:
                    await recalculate(self.session, from_id)
                await recalculate(self.session, to_id)

            if status == "completed":
                if from_id is not None:
                    await recalculate(self.session, from_id)
                await recalculate(self.session, to_id)

        # Only log if it's a P2P transfer, not a settlement or topup (those are logged in Payment/CashOut)
        # Actually, let's log all manual creations
        if source == "manual":
            await log_activity(
                self.session,
                tenant_id,
                created_by or to_id,
                "created",
                "transfer",
                transfer.id,
                {"amount": amount, "description": description},
            )

        if from_id is not None and status in ("pending", "progressing"):
            if self.queue:
                await self.queue.enqueue(
                    "send_debt_notification_job",
                    str(tenant_id),
                    str(from_id),
                    str(to_id),
                    amount,
                    description,
                    str(created_by) if created_by else None,
                )
            else:
                await self._notify_debtor_batch_settlement(
                    tenant_id=tenant_id,
                    from_id=from_id,
                    to_id=to_id,
                    transfer_amount=amount,
                    transfer_desc=description,
                    created_by=created_by,
                )

        if self.cache:
            await self.cache.clear_pattern(f"tenant:{tenant_id}:*")

        return transfer

    async def _notify_debtor_batch_settlement(
        self,
        tenant_id: uuid.UUID,
        from_id: uuid.UUID,
        to_id: uuid.UUID,
        transfer_amount: int,
        transfer_desc: str | None,
        created_by: uuid.UUID | None = None,
    ) -> None:
        """Helper to group the transfer into a SettlementBatch and notify the debtor via active channels."""
        # Fetch debtor and creditor names
        debtor = await self.session.get(TenantMember, from_id)
        creditor = await self.session.get(TenantMember, to_id)
        if not debtor or not creditor:
            return

        # Get/Create the batch settlement
        from app.services.settlements.service import SettlementService

        settlement_service = SettlementService(self.session)
        try:
            batch = await settlement_service.get_or_create_batch(
                tenant_id=tenant_id,
                from_member_id=from_id,
                to_member_id=to_id,
                created_by=created_by or to_id,
            )
        except Exception:
            # If no pending debts found (should not happen as we just inserted one), skip
            return

        # Create the notification message
        title = "Khoản nợ mới cần tất toán"
        desc_str = (
            f"Nội dung: {transfer_desc}" if transfer_desc else "Không có nội dung"
        )
        message = (
            f"Bạn có khoản nợ mới {transfer_amount:,} VND từ {creditor.name}. "
            f"{desc_str}. "
            f"Tổng dư nợ cần tất toán hiện tại: {batch.total_amount:,} VND."
        )

        # Construct composite notification channel
        from app.services.notifications.in_app import InAppChannel
        from app.services.notifications.telegram import TelegramChannel
        from app.services.notifications.composite import CompositeNotificationChannel
        from app.services.notifications.service import NotificationService

        in_app = InAppChannel(self.session)
        telegram = TelegramChannel(self.session)

        composite = CompositeNotificationChannel([in_app, telegram])
        notif_service = NotificationService(composite)

        # Dispatch notification
        await notif_service.create(
            tenant_id=tenant_id,
            member_id=from_id,
            type="debt_transfer_created",
            title=title,
            message=message,
            notif_metadata={"batch_id": str(batch.id)},
        )

    async def list_for_cash_out(self, cash_out_id: uuid.UUID) -> list[Transfer]:
        stmt = select(Transfer).where(Transfer.cash_out_id == cash_out_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_debt_summary(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID | None = None,
    ) -> dict:
        """Get aggregated debt summary across all transfers."""
        cache_key = f"tenant:{tenant_id}:member:{member_id or 'none'}:summary"
        if self.cache:
            cached_val = await self.cache.get(cache_key)
            if cached_val is not None:
                return cached_val

        statuses = ["pending", "progressing", "partially_paid"]

        # Total pending/partial amount and counts
        pending_stmt = select(
            func.coalesce(func.sum(Transfer.amount - Transfer.paid_amount), 0),
            func.count(),
        ).where(
            Transfer.tenant_id == tenant_id,
            Transfer.status.in_(statuses),
        )
        total_remaining, pending_count = (
            await self.session.execute(pending_stmt)
        ).one()

        # Partially-paid count
        partially_paid_stmt = select(func.count()).where(
            Transfer.tenant_id == tenant_id,
            Transfer.status == "partially_paid",
        )
        partially_paid_count = (
            await self.session.execute(partially_paid_stmt)
        ).scalar()

        # Progressing count
        progressing_stmt = select(func.count()).where(
            Transfer.tenant_id == tenant_id,
            Transfer.status == "progressing",
        )
        progressing_count = (await self.session.execute(progressing_stmt)).scalar()

        # My remaining debt and credit
        my_remaining = 0
        my_credit = 0
        if member_id:
            my_stmt = select(
                func.coalesce(func.sum(Transfer.amount - Transfer.paid_amount), 0)
            ).where(
                Transfer.tenant_id == tenant_id,
                Transfer.status.in_(statuses),
                Transfer.from_member_id == member_id,
            )
            my_remaining = (await self.session.execute(my_stmt)).scalar()
            from app.services.members.balance import credit as member_credit

            my_credit = await member_credit(self.session, member_id)

        summary = {
            "total_pending_amount": total_remaining,
            "total_remaining_amount": total_remaining,
            "pending_count": pending_count,
            "progressing_count": progressing_count,
            "partially_paid_count": partially_paid_count,
            "my_pending_amount": my_remaining,
            "my_remaining_amount": my_remaining,
            "my_credit": my_credit,
        }

        if self.cache:
            await self.cache.set(cache_key, summary, expire=600)

        return summary

    async def complete(
        self,
        transfer_id: uuid.UUID,
        *,
        settled_by_webhook_id: uuid.UUID | None = None,
        recalculate_balances: bool = True,
    ) -> Transfer:
        transfer = await self.session.get(Transfer, transfer_id)
        if not transfer:
            raise ValueError("Transfer not found")
        if transfer.status == "completed":
            return transfer
        if transfer.status not in ["pending", "progressing"]:
            raise ValueError(f"Cannot complete transfer with status: {transfer.status}")

        transfer.status = "completed"
        transfer.paid_amount = transfer.amount
        transfer.completed_at = datetime.now(UTC)
        transfer.settled_by_webhook_id = settled_by_webhook_id
        await self.session.flush()

        if recalculate_balances:
            if transfer.from_member_id is not None:
                await recalculate(self.session, transfer.from_member_id)
            await recalculate(self.session, transfer.to_member_id)

        await log_activity(
            self.session,
            transfer.tenant_id,
            transfer.to_member_id,  # Receiver typically completes
            "completed",
            "transfer",
            transfer.id,
        )

        if self.cache:
            await self.cache.clear_pattern(f"tenant:{transfer.tenant_id}:*")

        return transfer

    async def delete(self, tenant_id: uuid.UUID, transfer_id: uuid.UUID) -> bool:
        """
        Delete a transfer and reverse balance changes.

        Only manual (non-webhook settled) transfers can be deleted. Webhook-settled
        transfers are immutable sources of truth and must never be deleted.
        """
        transfer = await self.session.get(Transfer, transfer_id)
        if not transfer or transfer.tenant_id != tenant_id:
            return False

        # Webhook-settled or non-manual transfers are immutable sources of truth and cannot be deleted
        if transfer.settled_by_webhook_id is not None or transfer.source != "manual":
            raise ValueError(
                "Cannot delete a transfer settled via webhook or automatic source of truth"
            )

        # Double check if any linked payment webhook exists to make absolutely sure
        from app.models.payment import PaymentWebhook
        from sqlalchemy import select

        stmt = select(PaymentWebhook).where(
            PaymentWebhook.matched_transfer_id == transfer_id
        )
        result = await self.session.execute(stmt)
        webhook_exists = result.first()
        if webhook_exists:
            raise ValueError("Cannot delete a transfer linked to a payment webhook")

        from_id = transfer.from_member_id
        to_id = transfer.to_member_id

        # Cancel any pending settlement batches linked to this transfer
        await self._cancel_linked_settlements(transfer_id)

        await self.session.delete(transfer)
        await self.session.flush()

        # Recalculate balances to reverse the transfer effect
        if from_id is not None:
            await recalculate(self.session, from_id)
        await recalculate(self.session, to_id)

        await log_activity(
            self.session,
            tenant_id,
            to_id,  # Fallback
            "deleted",
            "transfer",
            transfer_id,
        )

        if self.cache:
            await self.cache.clear_pattern(f"tenant:{tenant_id}:*")

        return True

    async def _cancel_linked_settlements(self, transfer_id: uuid.UUID) -> None:
        """Cancel any pending settlement batches containing this transfer."""
        from app.models.settlement import SettlementBatch, settlement_batch_transfers

        # Find pending batches that contain this transfer
        stmt = (
            select(SettlementBatch)
            .join(
                settlement_batch_transfers,
                SettlementBatch.id == settlement_batch_transfers.c.settlement_batch_id,
            )
            .where(
                settlement_batch_transfers.c.transfer_id == transfer_id,
                SettlementBatch.status == "pending",
            )
        )
        result = await self.session.execute(stmt)
        affected_batches = list(result.scalars().all())

        for batch in affected_batches:
            batch.status = "cancelled"
            await log_activity(
                self.session,
                batch.tenant_id,
                batch.created_by,
                "auto_cancelled",
                "settlement_batch",
                batch.id,
                {"reason": "linked transfer deleted", "transfer_id": str(transfer_id)},
            )
        if affected_batches:
            await self.session.flush()

    async def list(
        self,
        tenant_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
        search: str | None = None,
    ) -> tuple[list[Transfer], int]:
        """
        List all transfers for a tenant.

        Args:
            tenant_id: Tenant UUID
            search: Optional search string to filter by member name

        Returns:
            Tuple of (List of Transfer instances, total count)
        """
        stmt = select(Transfer).where(Transfer.tenant_id == tenant_id)
        if status:
            stmt = stmt.where(Transfer.status == status)
        if search:
            Sender = aliased(TenantMember)
            Receiver = aliased(TenantMember)
            stmt = (
                stmt.outerjoin(Sender, Transfer.from_member_id == Sender.id)
                .outerjoin(Receiver, Transfer.to_member_id == Receiver.id)
                .where(
                    or_(
                        Sender.name.ilike(f"%{search}%"),
                        Receiver.name.ilike(f"%{search}%"),
                        Transfer.description.ilike(f"%{search}%"),
                    )
                )
            )
        stmt = stmt.order_by(Transfer.created_at.desc())
        return await self.repo.get_paginated(stmt=stmt, page=page, page_size=page_size)

    async def list_for_member(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
        search: str | None = None,
    ) -> tuple[list[Transfer], int]:
        """List transfers where the member is either sender or receiver."""
        stmt = select(Transfer).where(
            Transfer.tenant_id == tenant_id,
            (Transfer.from_member_id == member_id)
            | (Transfer.to_member_id == member_id),
        )
        if status:
            stmt = stmt.where(Transfer.status == status)
        if search:
            Sender = aliased(TenantMember)
            Receiver = aliased(TenantMember)
            stmt = (
                stmt.outerjoin(Sender, Transfer.from_member_id == Sender.id)
                .outerjoin(Receiver, Transfer.to_member_id == Receiver.id)
                .where(
                    or_(
                        Sender.name.ilike(f"%{search}%"),
                        Receiver.name.ilike(f"%{search}%"),
                        Transfer.description.ilike(f"%{search}%"),
                    )
                )
            )
        stmt = stmt.order_by(Transfer.created_at.desc())
        return await self.repo.get_paginated(stmt=stmt, page=page, page_size=page_size)
