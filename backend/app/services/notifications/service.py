import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification
from app.services.notifications.protocols import NotificationChannel


class NotificationService:
    """Service for managing notifications using pluggable channels."""

    def __init__(self, channel: NotificationChannel):
        self.channel = channel

    async def create(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        type: str,
        title: str,
        message: str | None = None,
    ) -> Notification:
        """
        Create a new notification.

        Args:
            tenant_id: Tenant UUID
            member_id: Member UUID to notify
            type: Notification type (payment_received, cash_out_closed, etc.)
            title: Notification title
            message: Optional notification message

        Returns:
            Created Notification instance (if channel supports retrieval)
        """
        notification_id = await self.channel.send(
            member_id=member_id,
            title=title,
            message=message or "",
            tenant_id=tenant_id,
            type=type,
        )

        # If channel returns an ID, fetch the notification
        if notification_id and hasattr(self.channel, "session"):
            stmt = select(Notification).where(Notification.id == notification_id)
            result = await self.channel.session.execute(stmt)
            return result.scalar_one()

        # Return a mock notification for channels that don't store in DB
        return Notification(
            id=notification_id or uuid.uuid4(),
            tenant_id=tenant_id,
            member_id=member_id,
            type=type,
            title=title,
            message=message,
            is_read=False,
        )

    async def mark_read(self, notification_id: uuid.UUID) -> bool:
        """
        Mark a notification as read.

        Args:
            notification_id: Notification UUID

        Returns:
            True if updated, False if not found
        """
        if not hasattr(self.channel, "session"):
            return False

        session: AsyncSession = self.channel.session  # type: ignore
        notification = await session.get(Notification, notification_id)
        if not notification:
            return False

        notification.is_read = True
        await session.flush()
        return True

    async def mark_all_read(self, tenant_id: uuid.UUID, member_id: uuid.UUID) -> int:
        """
        Mark all notifications as read for a member.

        Args:
            tenant_id: Tenant UUID
            member_id: Member UUID

        Returns:
            Number of notifications marked as read
        """
        if not hasattr(self.channel, "session"):
            return 0

        session: AsyncSession = self.channel.session  # type: ignore
        stmt = select(Notification).where(
            Notification.tenant_id == tenant_id,
            Notification.member_id == member_id,
            Notification.is_read.is_(False),
        )
        result = await session.execute(stmt)
        notifications = list(result.scalars().all())

        count = 0
        for notification in notifications:
            notification.is_read = True
            count += 1

        await session.flush()
        return count

    async def list_unread(
        self, tenant_id: uuid.UUID, member_id: uuid.UUID
    ) -> list[Notification]:
        """
        List unread notifications for a member.

        Args:
            tenant_id: Tenant UUID
            member_id: Member UUID

        Returns:
            List of unread Notification instances
        """
        if not hasattr(self.channel, "session"):
            return []

        session: AsyncSession = self.channel.session  # type: ignore
        stmt = select(Notification).where(
            Notification.tenant_id == tenant_id,
            Notification.member_id == member_id,
            Notification.is_read.is_(False),
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def list_notifications(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        *,
        unread_only: bool = False,
    ) -> list[Notification]:
        """List notifications for a member, optionally filtering to unread only."""
        if not hasattr(self.channel, "session"):
            return []

        session: AsyncSession = self.channel.session  # type: ignore
        stmt = select(Notification).where(
            Notification.tenant_id == tenant_id,
            Notification.member_id == member_id,
        )
        if unread_only:
            stmt = stmt.where(Notification.is_read.is_(False))

        stmt = stmt.order_by(Notification.created_at.desc())
        result = await session.execute(stmt)
        return list(result.scalars().all())
