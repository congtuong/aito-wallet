"""MCP tools for activity log queries."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_mcp.models.activity_log import ActivityLog
from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.repositories.member_repo import MemberRepo
from courtpay_mcp.tools._member_resolver import _resolve_member
from courtpay_mcp.tools._response import ok


async def get_activity_log(
    db: AsyncSession,
    tenant_id: str,
    member_identifier: str | None = None,
    limit: int = 20,
    action: str | None = None,
    entity_type: str | None = None,
) -> dict:
    """Get recent activity log for the group."""
    tenant_uuid = uuid.UUID(tenant_id)

    stmt = select(ActivityLog).where(ActivityLog.tenant_id == tenant_uuid)

    stmt = _apply_action_filters(stmt, action, entity_type)
    stmt = await _apply_member_filter(stmt, db, tenant_uuid, member_identifier)

    stmt = stmt.order_by(ActivityLog.created_at.desc()).limit(limit)

    result = await db.execute(stmt)
    logs = list(result.scalars().all())

    # Get member names
    member_names = await _load_member_names(db, logs)

    items = [_serialize_activity(log, member_names) for log in logs]

    return ok(
        f"{len(items)} activity log entries",
        {"activities": items},
    )


# --- Helpers ---

def _apply_action_filters(stmt, action: str | None, entity_type: str | None):
    """Apply the optional action and entity_type filters."""
    if action:
        stmt = stmt.where(ActivityLog.action == action)
    if entity_type:
        stmt = stmt.where(ActivityLog.entity_type == entity_type)
    return stmt


async def _apply_member_filter(stmt, db: AsyncSession, tenant_uuid: uuid.UUID, member_identifier: str | None):
    """Narrow the query to a single member when an identifier is given."""
    if not member_identifier:
        return stmt
    member_repo = MemberRepo(db)
    member = await _resolve_member(member_repo, tenant_uuid, member_identifier)
    if not member:
        raise ValueError(f"Member '{member_identifier}' not found.")
    return stmt.where(ActivityLog.member_id == member.id)


async def _load_member_names(db: AsyncSession, logs) -> dict[uuid.UUID, str]:
    """Map member ids to their display names for the given log rows."""
    member_ids = {log.member_id for log in logs}
    member_names: dict[uuid.UUID, str] = {}
    if member_ids:
        member_stmt = select(TenantMember).where(TenantMember.id.in_(member_ids))
        member_result = await db.execute(member_stmt)
        for m in member_result.scalars().all():
            member_names[m.id] = m.name
    return member_names


def _serialize_activity(log, member_names: dict[uuid.UUID, str]) -> dict:
    """Serialize a single activity log row."""
    return {
        "id": str(log.id),
        "member_name": member_names.get(log.member_id, "Unknown"),
        "action": log.action,
        "entity_type": log.entity_type,
        "entity_id": str(log.entity_id) if log.entity_id else None,
        "created_at": log.created_at.isoformat() if log.created_at else None,
    }
