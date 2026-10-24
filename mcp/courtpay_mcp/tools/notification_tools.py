"""MCP tools for notification management."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_mcp.repositories.notification_repo import NotificationRepo
from courtpay_mcp.tools._response import ok


async def list_notifications(
    db: AsyncSession,
    tenant_id: str,
    member_id: str,
    unread_only: bool = False,
    type: str | None = None,
) -> dict:
    """List notifications for the current authenticated member."""
    repo = NotificationRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    member_uuid = uuid.UUID(member_id)

    notifications = await repo.list_by_member(
        tenant_uuid, member_uuid, unread_only=unread_only, type=type,
    )

    items = [
        {
            "id": str(n.id),
            "title": n.title,
            "message": n.message,
            "type": n.type,
            "is_read": n.is_read,
            "actions": n.notif_metadata.get("actions", []) if n.notif_metadata and "actions" in n.notif_metadata else [],
        }
        for n in notifications
    ]

    return ok(
        f"{len(items)} notification(s) found",
        {"notifications": items},
    )


async def mark_notification_read(
    db: AsyncSession,
    tenant_id: str,
    member_id: str,
    notification_id: str,
) -> dict:
    """Mark a notification as read for the authenticated member."""
    repo = NotificationRepo(db)
    notif_uuid = uuid.UUID(notification_id)
    member_uuid = uuid.UUID(member_id)

    notif = await repo.mark_read(notif_uuid, member_uuid)
    if not notif:
        raise ValueError("Notification not found.")

    await db.commit()

    return ok(
        f"Notification '{notif.title}' marked as read.",
        {"notification_id": notification_id, "is_read": True},
    )


async def mark_all_notifications_read(
    db: AsyncSession,
    tenant_id: str,
    member_id: str,
) -> dict:
    """Mark all notifications as read for the authenticated member."""
    repo = NotificationRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    member_uuid = uuid.UUID(member_id)

    count = await repo.mark_all_read(tenant_uuid, member_uuid)
    await db.commit()

    return ok(
        f"Marked {count} notification(s) as read.",
        {"count": count},
    )
