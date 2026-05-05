"""MCP tools for activity log queries."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.activity_log import ActivityLog
from app.models.tenant_member import TenantMember
from app.repositories.member_repo import MemberRepo
from app.tools._response import ok


async def _resolve_member(repo: MemberRepo, tenant_uuid: uuid.UUID, identifier: str):
    member = await repo.get_by_name(tenant_uuid, identifier)
    if member is not None:
        return member
    try:
        member_uuid = uuid.UUID(identifier)
        member = await repo.get_by_id(member_uuid)
        if member and member.tenant_id == tenant_uuid:
            return member
        return None
    except ValueError:
        return None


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

    if action:
        stmt = stmt.where(ActivityLog.action == action)
    if entity_type:
        stmt = stmt.where(ActivityLog.entity_type == entity_type)

    if member_identifier:
        member_repo = MemberRepo(db)
        member = await _resolve_member(member_repo, tenant_uuid, member_identifier)
        if member:
            stmt = stmt.where(ActivityLog.member_id == member.id)

    stmt = stmt.order_by(ActivityLog.created_at.desc()).limit(limit)

    result = await db.execute(stmt)
    logs = list(result.scalars().all())

    # Get member names
    member_ids = {log.member_id for log in logs}
    member_names: dict[uuid.UUID, str] = {}
    if member_ids:
        member_stmt = select(TenantMember).where(TenantMember.id.in_(member_ids))
        member_result = await db.execute(member_stmt)
        for m in member_result.scalars().all():
            member_names[m.id] = m.name

    items = [
        {
            "id": str(log.id),
            "member_name": member_names.get(log.member_id, "Unknown"),
            "action": log.action,
            "entity_type": log.entity_type,
            "entity_id": str(log.entity_id) if log.entity_id else None,
            "created_at": log.created_at.isoformat() if log.created_at else None,
        }
        for log in logs
    ]

    return ok(
        f"{len(items)} activity log entries",
        {"activities": items},
    )
