"""MCP tools for transfer management."""
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.member_repo import MemberRepo
from app.repositories.transfer_repo import TransferRepo


async def create_transfer(
    db: AsyncSession,
    tenant_id: str,
    from_name: str,
    to_name: str,
    amount: int,
    description: str | None = None,
    created_by_name: str | None = None,
) -> str:
    """Create a money transfer between members.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        from_name: Sender name
        to_name: Receiver name
        amount: Amount in VND
        description: Optional description
        created_by_name: Name of member creating the transfer (defaults to sender)

    Returns:
        Confirmation message
    """
    member_repo = MemberRepo(db)
    transfer_repo = TransferRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    # Get members
    from_member = await member_repo.get_by_name(tenant_uuid, from_name)
    to_member = await member_repo.get_by_name(tenant_uuid, to_name)

    if not from_member:
        return f"Error: Sender '{from_name}' not found."
    if not to_member:
        return f"Error: Receiver '{to_name}' not found."

    # Get creator
    created_by = from_member
    if created_by_name:
        created_by = await member_repo.get_by_name(tenant_uuid, created_by_name)
        if not created_by:
            return f"Error: Creator '{created_by_name}' not found."

    # Create transfer
    try:
        transfer = await transfer_repo.create_and_update_balances(
            tenant_id=tenant_uuid,
            from_member_id=from_member.id,
            to_member_id=to_member.id,
            amount=amount,
            description=description,
            created_by=created_by.id,
        )

        desc_part = f" - {description}" if description else ""
        return f"Transfer created: {from_name} -> {to_name}: {amount:,} VND{desc_part}"
    except ValueError as e:
        return f"Error: {e}"


async def list_transfers(db: AsyncSession, tenant_id: str) -> str:
    """List all transfers for a tenant.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string

    Returns:
        Formatted string with transfer list
    """
    repo = TransferRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    transfers = await repo.list_by_tenant(tenant_uuid)

    if not transfers:
        return "No transfers found."

    # Get member names
    member_repo = MemberRepo(db)
    members = await member_repo.get_by_tenant(tenant_uuid)
    member_names = {m.id: m.name for m in members}

    lines = ["Transfers:", ""]
    for t in transfers:
        from_name = member_names.get(t.from_member_id, "Unknown")
        to_name = member_names.get(t.to_member_id, "Unknown")
        desc_part = f" - {t.description}" if t.description else ""
        lines.append(
            f"{from_name} -> {to_name}: {t.amount:,} VND{desc_part}"
        )

    return "\n".join(lines)
