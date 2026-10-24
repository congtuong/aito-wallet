"""Notification repository with tenant-specific operations."""

import uuid

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_mcp.models.notification import Notification
from courtpay_mcp.repositories.base import SQLAlchemyRepository


class NotificationRepo(SQLAlchemyRepository):
    """Repository for Notification model."""

    def __init__(self, session: AsyncSession):
        super().__init__(Notification, session)

    async def list_by_member(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        unread_only: bool = False,
        type: str | None = None,
    ) -> list[Notification]:
        """List notifications for a member with optional filters."""
        stmt = select(Notification).where(
            Notification.tenant_id == tenant_id,
            Notification.member_id == member_id,
        )
        if unread_only:
            stmt = stmt.where(Notification.is_read.is_(False))
        if type:
            stmt = stmt.where(Notification.type == type)

        stmt = stmt.order_by(Notification.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def mark_read(
        self, notification_id: uuid.UUID, member_id: uuid.UUID
    ) -> Notification | None:
        """Mark a notification as read."""
        stmt = select(Notification).where(
            Notification.id == notification_id,
            Notification.member_id == member_id,
        )
        result = await self.session.execute(stmt)
        notif = result.scalar_one_or_none()
        if notif:
            notif.is_read = True
            await self.session.flush()
        return notif

    async def mark_all_read(
        self, tenant_id: uuid.UUID, member_id: uuid.UUID
    ) -> int:
        """Mark all notifications as read for a member. Returns count updated."""
        stmt = (
            update(Notification)
            .where(
                Notification.tenant_id == tenant_id,
                Notification.member_id == member_id,
                Notification.is_read.is_(False),
            )
            .values(is_read=True)
        )
        result = await self.session.execute(stmt)
        await self.session.flush()
        return result.rowcount
