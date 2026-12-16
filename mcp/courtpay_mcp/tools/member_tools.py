"""MCP tools for member management."""
from datetime import UTC, datetime
import uuid
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from courtpay_mcp.models.activity_log import ActivityLog
from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.repositories.member_repo import MemberRepo
from courtpay_mcp.tools._authorization import STAFF_ROLES
from courtpay_mcp.tools._member_resolver import _resolve_member
from courtpay_mcp.tools._response import ok, fail


async def list_members(db: AsyncSession, tenant_id: str, search: str | None = None) -> dict:
    """List all members with their balances."""
    repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    members = [
        m
        for m in await repo.get_by_tenant(tenant_uuid, search=search)
        if m.archived_at is None
    ]

    items = [
        {
            "id": str(m.id),
            "name": m.name,
            "phone": m.phone,
            "email": m.email,
            "balance": m.balance,
            "role": m.role,
        }
        for m in members
    ]

    return ok(
        f"{len(items)} member(s) found",
        {"members": items},
    )


SELF_ALIASES = frozenset({"", "me", "self", "tôi", "toi", "mình"})


async def get_balance(
    db: AsyncSession, tenant_id: str, member_id: str | None = None
) -> dict:
    """Get a member's balance by name/ID, or the caller's own when omitted.

    "số dư của mình" has no name to pass, and asking the model to list members
    first to find its own row produced the wrong call. The caller's identity
    comes from the request context, never from the argument.
    """
    repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    text = (member_id or "").strip()
    member = None
    if text:
        member = await _resolve_member(repo, tenant_uuid, text)
        if member is None and text.lower() not in SELF_ALIASES:
            raise ValueError(f"Member '{member_id}' not found.")
    if member is None:
        from courtpay_mcp.tenant_context import get_member_id

        own = await repo.get_by_id(uuid.UUID(get_member_id()))
        member = (
            own
            if own
            and own.tenant_id == tenant_uuid
            and own.archived_at is None
            else None
        )
        if not member:
            raise ValueError("Current member not found in this tenant.")

    return ok(
        f"{member.name}'s balance: {member.balance:,} VND",
        {"id": str(member.id), "name": member.name, "balance": member.balance},
    )


async def add_member(
    db: AsyncSession,
    tenant_id: str,
    name: str,
    phone: str | None = None,
    email: str | None = None,
    requester_member_id: str | None = None,
) -> dict:
    """Add a new member to the group. Requires admin/owner.

    One of ``phone`` or ``email`` is required; either links a later
    account to this member row.
    """
    repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    # RBAC: only admin/owner can add members
    await _require_admin_or_owner(
        repo,
        tenant_uuid,
        requester_member_id,
        "Access denied: only admins or owners can add members.",
    )

    if not phone and not email:
        return fail("A phone number or email is required.")

    existing = await repo.get_by_name(tenant_uuid, name)
    if existing:
        return fail(f"Member '{name}' already exists.")

    normalized_email = email.lower().strip() if email else None
    if normalized_email:
        taken = await db.execute(
            select(TenantMember.id).where(
                TenantMember.tenant_id == tenant_uuid,
                func.lower(TenantMember.email) == normalized_email,
                TenantMember.archived_at.is_(None),
            )
        )
        if taken.scalar_one_or_none() is not None:
            return fail("Email already registered.")

    member = await repo.create(
        tenant_id=tenant_uuid,
        name=name,
        phone=phone,
        email=normalized_email,
        balance=0,
    )
    await db.commit()

    return ok(
        f"Member '{name}' added successfully.",
        {"id": str(member.id), "name": member.name, "balance": 0, "role": member.role},
    )


async def update_member(
    db: AsyncSession,
    tenant_id: str,
    member_identifier: str,
    name: str | None = None,
    role: str | None = None,
    phone: str | None = None,
    requester_member_id: str | None = None,
) -> dict:
    """Update a member's details. Role changes require admin/owner."""
    repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    member = await _resolve_member_or_raise(repo, tenant_uuid, member_identifier)

    # RBAC: only admin/owner can update members
    requester = await _authorize_member_update(
        repo, tenant_uuid, requester_member_id
    )

    await _apply_member_role(db, tenant_uuid, member, role, requester)
    await _apply_member_name(repo, tenant_uuid, member, name)
    _apply_member_phone(member, phone)

    if not _has_member_changes(name, role, phone):
        return fail("No changes specified.")

    await db.commit()

    return ok(
        f"Member '{member.name}' updated.",
        {"id": str(member.id), "name": member.name, "role": member.role},
    )


async def remove_member(
    db: AsyncSession,
    tenant_id: str,
    member_identifier: str,
    requester_member_id: str | None = None,
) -> dict:
    """Remove a member from the group. Requires admin/owner."""
    repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    # RBAC: only staff can remove members
    requester = await _require_admin_or_owner(
        repo,
        tenant_uuid,
        requester_member_id,
        "Access denied: only admins or owners can remove members.",
    )

    member = await _resolve_member_or_raise(repo, tenant_uuid, member_identifier)

    _ensure_member_not_owner(member, requester)
    await _ensure_no_pending_transfers(db, tenant_uuid, member)

    member_id = str(member.id)
    member_name = member.name
    # Archive instead of hard-deleting: transfers, approvals and activity rows
    # reference the member id. Archived rows are rejected by auth and resolvers.
    member.archived_at = datetime.now(UTC).replace(tzinfo=None)
    member.archived_reason = "user_requested"
    member.auth_version = (member.auth_version or 0) + 1
    db.add(
        ActivityLog(
            tenant_id=tenant_uuid,
            member_id=requester.id if requester else None,
            action="archived",
            entity_type="member",
            entity_id=member.id,
            changes={"reason": "user_requested"},
        )
    )
    await db.commit()

    return ok(
        f"Member '{member_name}' removed from the group.",
        {"id": member_id, "name": member_name, "removed": True},
    )


# --- Helpers ---

async def _require_admin_or_owner(
    repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    requester_member_id: str | None,
    denial_message: str,
) -> TenantMember | None:
    """RBAC guard: raise unless the requester is an active admin/owner."""
    if not requester_member_id:
        return None
    requester_uuid = uuid.UUID(requester_member_id)
    requester = await repo.get_by_id(requester_uuid)
    if (
        not requester
        or requester.tenant_id != tenant_uuid
        or requester.archived_at is not None
        or requester.role not in STAFF_ROLES
    ):
        raise ValueError(denial_message)
    return requester


async def _authorize_member_update(
    repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    requester_member_id: str | None,
) -> TenantMember | None:
    """RBAC guard: only admins/owners may update member details."""
    return await _require_admin_or_owner(
        repo,
        tenant_uuid,
        requester_member_id,
        "Access denied: only admins or owners can update member details.",
    )


async def _resolve_member_or_raise(
    repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    member_identifier: str,
):
    """Resolve a member within the tenant, raising when it is not found."""
    member = await _resolve_member(repo, tenant_uuid, member_identifier)
    if not member or member.tenant_id != tenant_uuid:
        raise ValueError(f"Member '{member_identifier}' not found.")
    return member


def _has_member_changes(name: str | None, role: str | None, phone: str | None) -> bool:
    """True when at least one updatable field was supplied."""
    return name is not None or role is not None or phone is not None


def _ensure_member_not_owner(member, requester: TenantMember | None = None) -> None:
    """Guard: owner and tenant_admin cannot be removed by lower roles."""
    if member.role == "owner":
        raise ValueError("Cannot remove the owner. Transfer ownership first.")
    if member.role == "tenant_admin" and (
        requester is None or requester.role != "owner"
    ):
        raise ValueError("Only an owner can remove a tenant_admin.")


async def _ensure_no_pending_transfers(
    db: AsyncSession,
    tenant_uuid: uuid.UUID,
    member,
) -> None:
    """Guard: a member with pending transfers cannot be removed."""
    from sqlalchemy import select
    from courtpay_mcp.models.transfer import Transfer

    pending_stmt = select(Transfer).where(
        Transfer.tenant_id == tenant_uuid,
        Transfer.status.in_(["pending", "progressing", "partially_paid"]),
        ((Transfer.from_member_id == member.id) | (Transfer.to_member_id == member.id)),
    )
    pending_result = await db.execute(pending_stmt)
    pending = list(pending_result.scalars().all())

    if pending:
        raise ValueError(
            f"Cannot remove: member has {len(pending)} pending transfer(s). "
            "Settle or cancel them first."
        )


async def _apply_member_role(
    db: AsyncSession,
    tenant_uuid: uuid.UUID,
    member: TenantMember,
    role: str | None,
    requester: TenantMember | None,
) -> None:
    """Validate and apply a role change, enforcing owner-only transitions."""
    if role is None:
        return
    valid_roles = {"owner", "tenant_admin", "admin", "member", "guest"}
    if role not in valid_roles:
        raise ValueError(f"Invalid role '{role}'. Must be one of: {', '.join(valid_roles)}")
    if role == member.role:
        return
    if member.role in ("owner", "tenant_admin") or role in ("owner", "tenant_admin"):
        if requester is None or requester.role != "owner":
            raise ValueError("Only an owner can grant or change the owner or tenant_admin role.")
    if member.role == "owner" and role != "owner":
        others = await db.execute(
            select(TenantMember.id).where(
                TenantMember.tenant_id == tenant_uuid,
                TenantMember.role == "owner",
                TenantMember.archived_at.is_(None),
                TenantMember.id != member.id,
            )
        )
        if others.scalar_one_or_none() is None:
            raise ValueError("A tenant must keep at least one owner.")
    member.role = role


async def _apply_member_name(
    repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    member,
    name: str | None,
) -> None:
    """Validate name uniqueness and apply a new name, if provided."""
    if name is None:
        return
    existing = await repo.get_by_name(tenant_uuid, name)
    if existing and existing.id != member.id:
        raise ValueError(f"Name '{name}' is already taken by another member.")
    member.name = name


def _apply_member_phone(member, phone: str | None) -> None:
    """Apply a new phone number, if provided."""
    if phone is None:
        return
    member.phone = phone
