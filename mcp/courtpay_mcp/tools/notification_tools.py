"""MCP tools for the authenticated member's tenant notifications."""

from uuid import UUID

from courtpay_mcp import backend
from courtpay_mcp.tools._response import ok


async def list_notifications(
    tenant_id: str,
    member_id: str,
    unread_only: bool = False,
    type: str | None = None,
) -> dict:
    """List the member's notifications, newest first."""
    notifications = await backend.paginate(
        f"/api/notifications/{tenant_id}",
        params={"unread_only": unread_only, "type": type},
        tenant_id=tenant_id,
        member_id=member_id,
    )
    items = [
        {
            "id": row["id"],
            "title": row["title"],
            "message": row.get("message"),
            "type": row["type"],
            "is_read": row["is_read"],
            "actions": (row.get("notif_metadata") or {}).get("actions", []),
        }
        for row in notifications
    ]
    return ok(f"{len(items)} notification(s) found", {"notifications": items})


async def mark_notification_read(
    tenant_id: str, member_id: str, notification_id: str
) -> dict:
    """Mark a notification as read for the authenticated member."""
    result = await backend.request(
        "PATCH",
        f"/api/notifications/{tenant_id}/{UUID(notification_id)}/read",
        tenant_id=tenant_id,
        member_id=member_id,
    )
    if not result["success"]:
        raise ValueError("Notification not found.")
    return ok(
        "Notification marked as read.",
        {"notification_id": notification_id, "is_read": True},
    )


async def mark_all_notifications_read(tenant_id: str, member_id: str) -> dict:
    """Mark all notifications as read for the authenticated member."""
    result = await backend.request(
        "POST",
        f"/api/notifications/{tenant_id}/read-all",
        tenant_id=tenant_id,
        member_id=member_id,
    )
    count = result["count"]
    return ok(f"Marked {count} notification(s) as read.", {"count": count})
