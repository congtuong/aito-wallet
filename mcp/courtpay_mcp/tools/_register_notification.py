"""MCP tools for the notification domain.

The MCP server owns the tool signature and docstring; the
implementation lives in ``courtpay_mcp.tools.notification_tools``.
"""

from courtpay_mcp.server import current_db
from courtpay_mcp.tools._registration import mcp_tool
from courtpay_mcp.tenant_context import get_member_id, get_tenant_id
from courtpay_mcp.tools import notification_tools





@mcp_tool
async def list_notifications(
    unread_only: bool = False,
    type: str | None = None,
) -> dict:
    """List notifications for the current authenticated member.

    Args:
        unread_only: Set to true to show only unread notifications.
        type: Filter by notification type (e.g., 'payment', 'reminder').

    Returns:
        Structured response with notification list.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await notification_tools.list_notifications(
            db, tenant_id, member_id, unread_only, type,
        )


@mcp_tool
async def mark_notification_read(
    notification_id: str,
) -> dict:
    """Mark a notification as read for the authenticated member.

    Args:
        notification_id: The UUID of the notification.

    Returns:
        Structured dict: {success, message, data: {notification_id, is_read}}.

    Raises:
        ValueError: If notification not found.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await notification_tools.mark_notification_read(
            db, tenant_id, member_id, notification_id,
        )


@mcp_tool
async def mark_all_notifications_read() -> dict:
    """Mark all notifications as read for the authenticated member.

    Returns:
        Structured dict: {success, message, data: {count}}.
    """
    tenant_id = get_tenant_id()
    member_id = get_member_id()
    async with current_db() as db:
        return await notification_tools.mark_all_notifications_read(
            db, tenant_id, member_id,
        )
