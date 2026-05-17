import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification
from app.services.notifications.protocols import NotificationChannel
from app.shared.repository import SQLAlchemyRepository


class NotificationService:
    """Service for managing notifications using pluggable channels."""

    def __init__(self, channel: NotificationChannel):
        self.channel = channel
        if hasattr(channel, "session"):
            self.repo = SQLAlchemyRepository(Notification, channel.session)  # type: ignore

    async def create(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        type: str,
        title: str,
        message: str | None = None,
        notif_metadata: dict | None = None,
    ) -> Notification:
        """
        Create a new notification.

        Args:
            tenant_id: Tenant UUID
            member_id: Member UUID to notify
            type: Notification type (payment_received, cash_out_closed, etc.)
            title: Notification title
            message: Optional notification message
            notif_metadata: Optional notification metadata (e.g., quick actions)

        Returns:
            Created Notification instance (if channel supports retrieval)
        """
        notification_id = await self.channel.send(
            member_id=member_id,
            title=title,
            message=message or "",
            tenant_id=tenant_id,
            type=type,
            notif_metadata=notif_metadata,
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
            notif_metadata=notif_metadata,
            is_read=False,
        )

    async def mark_read(
        self, notification_id: uuid.UUID, requester_member_id: uuid.UUID
    ) -> bool:
        """
        Mark a notification as read.
        """
        if not hasattr(self.channel, "session"):
            return False

        session: AsyncSession = self.channel.session  # type: ignore
        notification = await session.get(Notification, notification_id)
        if not notification:
            return False

        if notification.member_id != requester_member_id:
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
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Notification], int]:
        """List notifications for a member, optionally filtering to unread only."""
        if not hasattr(self.channel, "session"):
            return [], 0

        stmt = select(Notification).where(
            Notification.tenant_id == tenant_id,
            Notification.member_id == member_id,
        )
        if unread_only:
            stmt = stmt.where(Notification.is_read.is_(False))

        stmt = stmt.order_by(Notification.created_at.desc())
        return await self.repo.get_paginated(stmt=stmt, page=page, page_size=page_size)

    async def mark_all_read_global(self, user_id: uuid.UUID) -> int:
        """
        Mark all notifications as read for a user across all tenants.

        Args:
            user_id: User UUID

        Returns:
            Number of notifications marked as read
        """
        if not hasattr(self.channel, "session"):
            return 0

        from app.models.tenant_member import TenantMember

        session: AsyncSession = self.channel.session  # type: ignore

        member_ids_stmt = select(TenantMember.id).where(
            TenantMember.user_id == user_id,
        )
        member_result = await session.execute(member_ids_stmt)
        member_ids = [row[0] for row in member_result.all()]

        if not member_ids:
            return 0

        stmt = select(Notification).where(
            Notification.member_id.in_(member_ids),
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

    async def mark_read_global(
        self, notification_id: uuid.UUID, user_id: uuid.UUID
    ) -> bool:
        """
        Mark a notification as read (global, user-scoped).

        Args:
            notification_id: Notification UUID
            user_id: User UUID (owner check via member)

        Returns:
            True if marked as read
        """
        if not hasattr(self.channel, "session"):
            return False

        from app.models.tenant_member import TenantMember

        session: AsyncSession = self.channel.session  # type: ignore

        notification = await session.get(Notification, notification_id)
        if not notification:
            return False

        # Verify the notification belongs to a member of this user
        member = await session.get(TenantMember, notification.member_id)
        if not member or member.user_id != user_id:
            return False

        notification.is_read = True
        await session.flush()
        return True

    async def list_global_notifications(
        self,
        user_id: uuid.UUID,
        *,
        unread_only: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Notification], int]:
        """List notifications for a user across all tenants they belong to."""
        if not hasattr(self.channel, "session"):
            return [], 0

        from sqlalchemy import func

        from app.models.tenant import Tenant
        from app.models.tenant_member import TenantMember

        session: AsyncSession = self.channel.session  # type: ignore

        # Base statement with joins
        stmt = (
            select(Notification, Tenant.name.label("tenant_name"))
            .join(TenantMember, Notification.member_id == TenantMember.id)
            .join(Tenant, Notification.tenant_id == Tenant.id)
            .where(TenantMember.user_id == user_id)
        )

        if unread_only:
            stmt = stmt.where(Notification.is_read.is_(False))

        stmt = stmt.order_by(Notification.created_at.desc())

        # Get total count
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await session.execute(count_stmt)
        total_count = total.scalar_one()

        # Paginate
        stmt = stmt.limit(page_size).offset((page - 1) * page_size)
        result = await session.execute(stmt)

        items = []
        for row in result.all():
            notif = row[0]
            notif.tenant_name = row[1]
            items.append(notif)

        return items, total_count
