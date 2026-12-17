"""Read-side notification operations.

Writes go through ``NotificationOutbox.enqueue`` (in domain services).
This service handles list/mark-read queries via the shared
``SQLAlchemyRepository`` so routers stay free of raw SQL.
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.notification import Notification
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.shared.repository import SQLAlchemyRepository


class NotificationService:
    """Read-side service for notifications — list, paginate, mark-read."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = SQLAlchemyRepository(Notification, session)

    async def list_for_user(
        self,
        user_id: uuid.UUID,
        *,
        unread_only: bool,
        page: int,
        page_size: int,
    ) -> tuple[list[tuple[Notification, str]], int]:
        """List notifications across all tenants for a user, joined with tenant name."""
        member_ids = await self._member_ids_for_user(user_id)
        if not member_ids:
            return [], 0

        stmt = (
            select(Notification, Tenant.name.label("tenant_name"))
            .join(TenantMember, Notification.member_id == TenantMember.id)
            .join(Tenant, Notification.tenant_id == Tenant.id)
            .where(
                TenantMember.user_id == user_id,
                # The recipient must belong to the notification's own
                # tenant: a row addressed to a member of another tenant is
                # injection, not a message for this user.
                Notification.tenant_id == TenantMember.tenant_id,
            )
        )
        if unread_only:
            stmt = stmt.where(Notification.is_read.is_(False))
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = (await self.session.execute(count_stmt)).scalar() or 0
        page_stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        rows = (await self.session.execute(page_stmt)).all()
        return [
            (notification, tenant_name) for notification, tenant_name in rows
        ], total

    async def mark_read_for_user(
        self, user_id: uuid.UUID, notification_id: uuid.UUID
    ) -> bool:
        """Mark a notification read if it belongs to one of the user's memberships."""
        notification = await self.repo.get_by_id(notification_id)
        if notification is None:
            return False
        if not await self._notification_belongs_to_user(notification, user_id):
            return False
        notification.is_read = True
        await self.session.flush()
        return True

    async def mark_all_read_for_user(self, user_id: uuid.UUID) -> int:
        """Mark every unread notification for the user as read; return count."""
        member_ids = await self._member_ids_for_user(user_id)
        if not member_ids:
            return 0
        stmt = select(Notification).where(
            Notification.member_id.in_(member_ids),
            Notification.is_read.is_(False),
        )
        notifications = list((await self.session.execute(stmt)).scalars().all())
        for notification in notifications:
            notification.is_read = True
        await self.session.flush()
        return len(notifications)

    async def list_for_member(
        self,
        member_id: uuid.UUID,
        tenant_id: uuid.UUID,
        *,
        unread_only: bool,
        page: int,
        page_size: int,
        notification_type: str | None = None,
    ) -> tuple[list[Notification], int]:
        """List notifications for a single member within a tenant."""
        filters: dict = {"tenant_id": tenant_id, "member_id": member_id}
        stmt = select(Notification).where(
            Notification.tenant_id == tenant_id,
            Notification.member_id == member_id,
        )
        if unread_only:
            stmt = stmt.where(Notification.is_read.is_(False))
        if notification_type:
            stmt = stmt.where(Notification.type == notification_type)
        stmt = stmt.order_by(
            Notification.created_at.desc(),
            Notification.id.desc(),
        )
        return await self.repo.get_paginated(
            stmt=stmt, page=page, page_size=page_size, **filters
        )

    async def mark_read_for_member(
        self, member_id: uuid.UUID, notification_id: uuid.UUID
    ) -> bool:
        """Mark a notification read if it belongs to the given member."""
        notification = await self.repo.get_by_id(notification_id)
        if notification is None or notification.member_id != member_id:
            return False
        notification.is_read = True
        await self.session.flush()
        return True

    async def mark_all_read_for_member(
        self, tenant_id: uuid.UUID, member_id: uuid.UUID
    ) -> int:
        """Mark every unread notification for the member as read; return count."""
        stmt = select(Notification).where(
            Notification.tenant_id == tenant_id,
            Notification.member_id == member_id,
            Notification.is_read.is_(False),
        )
        notifications = list((await self.session.execute(stmt)).scalars().all())
        for notification in notifications:
            notification.is_read = True
        await self.session.flush()
        return len(notifications)

    async def _member_ids_for_user(self, user_id: uuid.UUID) -> list[uuid.UUID]:
        stmt = select(TenantMember.id).where(TenantMember.user_id == user_id)
        return [row[0] for row in (await self.session.execute(stmt)).all()]

    async def _notification_belongs_to_user(
        self, notification: Notification, user_id: uuid.UUID
    ) -> bool:
        member = await self.session.get(TenantMember, notification.member_id)
        return member is not None and member.user_id == user_id
