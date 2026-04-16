"""MCP tools for member management."""
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.member_repo import MemberRepo


async def list_members(db: AsyncSession, tenant_id: str) -> str:
    """List all members with their balances.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string

    Returns:
        Formatted string with member list and balances
    """
    repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    members = await repo.get_by_tenant(tenant_uuid)

    if not members:
        return "No members found for this tenant."

    lines = ["Members:", ""]
    for member in members:
        balance_str = f"{member.balance:,} VND"
        if member.balance < 0:
            balance_str = f"OWES {abs(member.balance):,} VND"
        lines.append(f"- {member.name} (ID: {member.id}): {balance_str}")

    return "\n".join(lines)


async def get_balance(db: AsyncSession, tenant_id: str, member_id: str) -> str:
    """Get the balance for a specific member by ID.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        member_id: Member UUID as string

    Returns:
        Formatted string with balance
    """
    repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    member = await repo.get_by_name(tenant_uuid, member_id)

    if member is None:
        try:
            member = await repo.get_by_id(uuid.UUID(member_id))
        except ValueError:
            member = None

    if not member:
        raise ValueError(f"Member '{member_id}' not found.")

    balance = member.balance
    name = member.name
    balance_str = f"{balance:,} VND"
    if balance < 0:
        balance_str = f"OWES {abs(balance):,} VND"

    return f"{name}'s balance: {balance_str}"


async def add_member(db: AsyncSession, tenant_id: str, name: str) -> str:
    """Add a new member (ghost member) to the group.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        name: Member name

    Returns:
        Confirmation message
    """
    repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    # Check if member already exists
    existing = await repo.get_by_name(tenant_uuid, name)
    if existing:
        return f"Member '{name}' already exists."

    member = await repo.create(
        tenant_id=tenant_uuid,
        name=name,
        balance=0,
    )
    await db.commit()

    return f"Member '{name}' added successfully. ID: {member.id}"
