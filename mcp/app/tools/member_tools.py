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
        lines.append(f"- {member.name}: {balance_str}")

    return "\n".join(lines)


async def get_balance(db: AsyncSession, tenant_id: str, name: str) -> str:
    """Get the balance for a specific member.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        name: Member name

    Returns:
        Formatted string with balance
    """
    repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    balance = await repo.get_balance(tenant_uuid, name)

    if balance is None:
        return f"Member '{name}' not found."

    balance_str = f"{balance:,} VND"
    if balance < 0:
        balance_str = f"OWES {abs(balance):,} VND"

    return f"{name}'s balance: {balance_str}"
