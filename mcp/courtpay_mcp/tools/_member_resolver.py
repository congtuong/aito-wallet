"""Shared member resolver for MCP tools.

Resolves an active member by exact name, falling back to a tenant-scoped
UUID lookup. Kept in one place so every tool resolves members identically
and archived rows stay invisible.
"""

import uuid

from sqlalchemy import select

from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.repositories.member_repo import MemberRepo


async def _resolve_member(repo: MemberRepo, tenant_uuid: uuid.UUID, identifier: str):
    stmt = select(TenantMember).where(
        TenantMember.tenant_id == tenant_uuid,
        TenantMember.name == identifier,
        TenantMember.archived_at.is_(None),
    )
    result = await repo.session.execute(stmt)
    matches = list(result.scalars().all())
    if len(matches) > 1:
        raise ValueError(
            f"Multiple members match name '{identifier}'. Use the member UUID."
        )
    if matches:
        return matches[0]

    try:
        member_uuid = uuid.UUID(identifier)
    except ValueError:
        return None
    member = await repo.get_by_id(member_uuid)
    if (
        member
        and member.tenant_id == tenant_uuid
        and member.archived_at is None
    ):
        return member
    return None
