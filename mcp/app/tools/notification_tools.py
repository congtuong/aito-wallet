"""MCP tools for notification management."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.member_repo import MemberRepo
from app.repositories.notification_repo import NotificationRepo
from app.tools._response import ok


async def _resolve_member(repo: MemberRepo, tenant_uuid: uuid.UUID, identifier: str):
    member = await repo.get_by_name(tenant_uuid, identifier)
    if member is not None:
        return member
    try:
        return await repo.get_by_id(uuid.UUID(identifier))
    except ValueError:
        return None


async def list_notifications(
    db: AsyncSession,
    tenant_id: str,
    member_identifier: str,
    unread_only: bool = False,
    type: str | None = None,
) -> dict:
    """List notifications for a member."""
    repo = NotificationRepo(db)
    member_repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    member = await _resolve_member(member_repo, tenant_uuid, member_identifier)
    if not member:
        raise ValueError(f"Member '{member_identifier}' not found.")

    notifications = await repo.list_by_member(
        tenant_uuid, member.id, unread_only=unread_only, type=type,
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
    member_identifier: str,
    notification_id: str,
) -> dict:
    """Mark a notification as read."""
    repo = NotificationRepo(db)
    member_repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    notif_uuid = uuid.UUID(notification_id)

    member = await _resolve_member(member_repo, tenant_uuid, member_identifier)
    if not member:
        raise ValueError(f"Member '{member_identifier}' not found.")

    notif = await repo.mark_read(notif_uuid, member.id)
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
    member_identifier: str,
) -> dict:
    """Mark all notifications as read for a member."""
    repo = NotificationRepo(db)
    member_repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    member = await _resolve_member(member_repo, tenant_uuid, member_identifier)
    if not member:
        raise ValueError(f"Member '{member_identifier}' not found.")

    count = await repo.mark_all_read(tenant_uuid, member.id)
    await db.commit()

    return ok(
        f"Marked {count} notification(s) as read.",
        {"count": count},
    )
