"""MCP tools for member management."""
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.member_repo import MemberRepo
from app.tools._response import ok, fail


async def _resolve_member(repo: MemberRepo, tenant_uuid: uuid.UUID, identifier: str):
    """Resolve member by name or UUID."""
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


async def list_members(db: AsyncSession, tenant_id: str, search: str | None = None) -> dict:
    """List all members with their balances."""
    repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    members = await repo.get_by_tenant(tenant_uuid, search=search)

    items = [
        {"id": str(m.id), "name": m.name, "balance": m.balance, "role": m.role}
        for m in members
    ]

    return ok(
        f"{len(items)} member(s) found",
        {"members": items},
    )


async def get_balance(db: AsyncSession, tenant_id: str, member_id: str) -> dict:
    """Get the balance for a specific member by name or ID."""
    repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    member = await _resolve_member(repo, tenant_uuid, member_id)

    if not member:
        raise ValueError(f"Member '{member_id}' not found.")

    return ok(
        f"{member.name}'s balance: {member.balance:,} VND",
        {"id": str(member.id), "name": member.name, "balance": member.balance},
    )


async def add_member(
    db: AsyncSession,
    tenant_id: str,
    name: str,
    phone: str | None = None,
    requester_member_id: str | None = None,
) -> dict:
    """Add a new member (ghost member) to the group. Requires admin/owner."""
    repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    # RBAC: only admin/owner can add members
    if requester_member_id:
        requester_uuid = uuid.UUID(requester_member_id)
        requester = await repo.get_by_id(requester_uuid)
        if not requester or requester.tenant_id != tenant_uuid or requester.role not in ("admin", "owner"):
            raise ValueError("Access denied: only admins or owners can add members.")

    existing = await repo.get_by_name(tenant_uuid, name)
    if existing:
        return fail(f"Member '{name}' already exists.")

    member = await repo.create(tenant_id=tenant_uuid, name=name, phone=phone, balance=0)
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

    member = await _resolve_member(repo, tenant_uuid, member_identifier)
    if not member or member.tenant_id != tenant_uuid:
        raise ValueError(f"Member '{member_identifier}' not found.")

    # RBAC: only admin/owner can update members
    if requester_member_id:
        requester_uuid = uuid.UUID(requester_member_id)
        requester = await repo.get_by_id(requester_uuid)
        if not requester or requester.tenant_id != tenant_uuid or requester.role not in ("admin", "owner"):
            raise ValueError("Access denied: only admins or owners can update member details.")

    if role is not None:
        valid_roles = {"owner", "admin", "member", "guest"}
        if role not in valid_roles:
            raise ValueError(f"Invalid role '{role}'. Must be one of: {', '.join(valid_roles)}")
        member.role = role

    if name is not None:
        existing = await repo.get_by_name(tenant_uuid, name)
        if existing and existing.id != member.id:
            raise ValueError(f"Name '{name}' is already taken by another member.")
        member.name = name

    if phone is not None:
        member.phone = phone

    if name is None and role is None and phone is None:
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
    from sqlalchemy import select
    from app.models.transfer import Transfer

    repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    # RBAC: only admin/owner can remove members
    if requester_member_id:
        requester_uuid = uuid.UUID(requester_member_id)
        requester = await repo.get_by_id(requester_uuid)
        if not requester or requester.tenant_id != tenant_uuid or requester.role not in ("admin", "owner"):
            raise ValueError("Access denied: only admins or owners can remove members.")

    member = await _resolve_member(repo, tenant_uuid, member_identifier)
    if not member or member.tenant_id != tenant_uuid:
        raise ValueError(f"Member '{member_identifier}' not found.")

    if member.role == "owner":
        raise ValueError("Cannot remove the owner. Transfer ownership first.")

    pending_stmt = select(Transfer).where(
        Transfer.tenant_id == tenant_uuid,
        Transfer.status == "pending",
        ((Transfer.from_member_id == member.id) | (Transfer.to_member_id == member.id)),
    )
    pending_result = await db.execute(pending_stmt)
    pending = list(pending_result.scalars().all())

    if pending:
        raise ValueError(
            f"Cannot remove: member has {len(pending)} pending transfer(s). "
            "Settle or cancel them first."
        )

    member_id = str(member.id)
    member_name = member.name
    await db.delete(member)
    await db.commit()

    return ok(
        f"Member '{member_name}' removed from the group.",
        {"id": member_id, "name": member_name, "removed": True},
    )
