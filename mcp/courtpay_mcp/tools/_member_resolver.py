"""Shared member resolver for MCP tools.

Resolves a member by name, falling back to a tenant-scoped UUID lookup.
Kept in one place so every tool resolves members identically.
"""

import uuid

from courtpay_mcp.repositories.member_repo import MemberRepo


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
