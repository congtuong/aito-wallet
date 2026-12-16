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

# Roles that may administer a tenant. Kept in one place so every tool agrees
# that tenant_admin is as privileged as admin/owner.
STAFF_ROLES = frozenset({"owner", "admin", "tenant_admin"})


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
    requester_member = await require_active_member(
        member_repo, tenant_uuid, requester_member_id, denial_message
    )
    if _is_creator(creator_id, requester_member.id):
        return
    if not is_tenant_admin(requester_member, tenant_uuid):
        raise ValueError(denial_message)


async def require_active_member(
    member_repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    requester_member_id: str,
    denial_message: str = "Access denied: invalid member context.",
) -> TenantMember:
    """Resolve the requester and require an active member of the tenant."""
    requester_member = await member_repo.get_by_id(uuid.UUID(requester_member_id))
    if (
        not requester_member
        or requester_member.tenant_id != tenant_uuid
        or requester_member.archived_at is not None
    ):
        raise ValueError(denial_message)
    return requester_member


def _is_creator(creator_id: uuid.UUID | str | None, requester_uuid: uuid.UUID) -> bool:
    """Return True when ``creator_id`` refers to the requesting member."""
    if creator_id is None:
        return False
    return uuid.UUID(str(creator_id)) == requester_uuid


def is_tenant_admin(member: TenantMember | None, tenant_uuid: uuid.UUID) -> bool:
    """Return True when ``member`` is an active staff member of ``tenant_uuid``."""
    if not member or member.archived_at is not None:
        return False
    return member.tenant_id == tenant_uuid and member.role in STAFF_ROLES
