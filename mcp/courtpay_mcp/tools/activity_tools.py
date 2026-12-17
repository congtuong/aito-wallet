"""MCP tools for the backend's tenant activity feed."""

from courtpay_mcp import backend
from courtpay_mcp.tools._member_resolver import resolve_member_id
from courtpay_mcp.tools._response import ok


async def get_activity_log(
    tenant_id: str,
    actor_name: str | None = None,
    limit: int = 20,
    event: str | None = None,
    entity_type: str | None = None,
    *,
    from_date: str | None = None,
    to_date: str | None = None,
) -> dict:
    """Get the most recent matching page of tenant activities."""
    actor = await resolve_member_id(tenant_id, actor_name) if actor_name else None
    page = await backend.request(
        "GET",
        f"/api/activity/{tenant_id}",
        params={
            "page_size": min(limit, 100),
            "event": event,
            "actor": actor,
            "entity_type": entity_type,
            "from": from_date,
            "to": to_date,
        },
        tenant_id=tenant_id,
    )
    items = []
    for row in page["items"]:
        name = row["member_name"] or "Unknown"
        items.append(
            {
                "id": row["id"],
                "member_name": name,
                "actor_name": name,
                "action": row["action"],
                "entity_type": row["entity_type"],
                "entity_id": row["entity_id"],
                "changes": row.get("changes"),
                "created_at": row["created_at"],
            }
        )
    return ok(f"{len(items)} activity log entries", {"activities": items})
