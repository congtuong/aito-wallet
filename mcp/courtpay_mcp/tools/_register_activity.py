"""MCP tools for the activity domain.

The MCP server owns the tool signature and docstring; the
implementation lives in ``courtpay_mcp.tools.activity_tools``.
"""

from courtpay_mcp.server import current_db
from courtpay_mcp.tools._registration import mcp_tool
from courtpay_mcp.tenant_context import get_tenant_id
from courtpay_mcp.tools import activity_tools





@mcp_tool
async def get_activity_log(
    member_identifier: str | None = None,
    limit: int = 20,
    action: str | None = None,
    entity_type: str | None = None,
) -> dict:
    """Get recent activity log for the group.

    Args:
        member_identifier: Filter by member name/ID (optional).
        limit: Maximum number of entries to return (default 20, max 100).
        action: Filter by action type (e.g., 'created', 'closed', 'deleted').
        entity_type: Filter by entity type (e.g., 'cash_out', 'transfer', 'member').

    Returns:
        Structured response with activity log entries.
    """
    tenant_id = get_tenant_id()
    async with current_db() as db:
        return await activity_tools.get_activity_log(
            db, tenant_id, member_identifier, min(limit, 100), action, entity_type,
        )
