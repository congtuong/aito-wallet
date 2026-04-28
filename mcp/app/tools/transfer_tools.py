"""MCP tools for transfer management."""
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.member_repo import MemberRepo
from app.repositories.transfer_repo import TransferRepo


async def _resolve_member(
    member_repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    member_identifier: str,
):
    member = await member_repo.get_by_name(tenant_uuid, member_identifier)
    if member is not None:
        return member

    try:
        return await member_repo.get_by_id(uuid.UUID(member_identifier))
    except ValueError:
        return None


async def create_transfer(
    db: AsyncSession,
    tenant_id: str,
    from_id: str,
    to_id: str,
    amount: int,
    description: str | None = None,
    created_by_id: str | None = None,
) -> str:
    """Create a money transfer between members.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        from_id: Sender member ID
        to_id: Receiver member ID
        amount: Amount in VND
        description: Optional description
        created_by_id: ID of member creating the transfer (defaults to sender)

    Returns:
        Confirmation message
    """
    member_repo = MemberRepo(db)
    transfer_repo = TransferRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    # Get members
    from_member = await _resolve_member(member_repo, tenant_uuid, from_id)
    to_member = await _resolve_member(member_repo, tenant_uuid, to_id)

    if not from_member:
        raise ValueError(f"Sender '{from_id}' not found.")
    if not to_member:
        raise ValueError(f"Receiver '{to_id}' not found.")

    # Get creator
    created_by_uuid = from_member.id
    if created_by_id:
        created_by_member = await _resolve_member(member_repo, tenant_uuid, created_by_id)
        if not created_by_member:
            raise ValueError(f"Creator '{created_by_id}' not found.")
        created_by_uuid = created_by_member.id

    # Create transfer
    try:
        transfer = await transfer_repo.create_and_update_balances(
            tenant_id=tenant_uuid,
            from_member_id=from_member.id,
            to_member_id=to_member.id,
            amount=amount,
            description=description,
            created_by=created_by_uuid,
        )

        await db.commit()

        desc_part = f" - {description}" if description else ""
        return f"Transfer created: {from_member.name} -> {to_member.name}: {amount:,} VND{desc_part}"
    except ValueError as e:
        await db.rollback()
        raise ValueError(f"Transfer error: {e}")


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
