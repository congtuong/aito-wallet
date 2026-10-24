"""Shared authorization checks for MCP tools.

Every MCP tool that mutates a tenant-scoped record needs the same
question answered: may this requester act on it? The answer is always
one of two — the member who owns the record, or an admin/owner of the
tenant. Keeping the rule in one place means every tool enforces it
identically.
"""

import uuid

from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.repositories.member_repo import MemberRepo


async def authorize_creator_or_admin(
    member_repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    requester_member_id: str | None,
    creator_id: uuid.UUID | str | None,
    denial_message: str,
) -> None:
    """Authorize a requester against the record's creator.

    ``requester_member_id`` of ``None`` means the caller did not identify
    itself; that is the caller's decision to make before calling, so the
    check is skipped.

    Raises ``ValueError`` with ``denial_message`` when the requester is
    neither the creator nor an admin/owner of the tenant.
    """
    if not requester_member_id:
        return
    requester_uuid = uuid.UUID(requester_member_id)
    if _is_creator(creator_id, requester_uuid):
        return
    requester_member = await member_repo.get_by_id(requester_uuid)
    if not is_tenant_admin(requester_member, tenant_uuid):
        raise ValueError(denial_message)


def _is_creator(creator_id: uuid.UUID | str | None, requester_uuid: uuid.UUID) -> bool:
    """Return True when ``creator_id`` refers to the requesting member."""
    if creator_id is None:
        return False
    return uuid.UUID(str(creator_id)) == requester_uuid


def is_tenant_admin(member: TenantMember | None, tenant_uuid: uuid.UUID) -> bool:
    """Return True when ``member`` is an admin or owner of ``tenant_uuid``."""
    if not member:
        return False
    return member.tenant_id == tenant_uuid and member.role in ("admin", "owner")
