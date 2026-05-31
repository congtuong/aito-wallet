"""MCP tools for transfer management."""
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.member_repo import MemberRepo
from app.repositories.transfer_repo import TransferRepo
from app.tools._response import ok


async def _resolve_member(
    member_repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    member_identifier: str,
):
    member = await member_repo.get_by_name(tenant_uuid, member_identifier)
    if member is not None:
        return member

    try:
        member_uuid = uuid.UUID(member_identifier)
        member = await member_repo.get_by_id(member_uuid)
        if member and member.tenant_id == tenant_uuid:
            return member
        return None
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
    requester_member_id: str | None = None,
) -> dict:
    """Create a money transfer between members."""
    member_repo = MemberRepo(db)
    transfer_repo = TransferRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    from_member = await _resolve_member(member_repo, tenant_uuid, from_id)
    to_member = await _resolve_member(member_repo, tenant_uuid, to_id)

    if not from_member:
        raise ValueError(f"Sender '{from_id}' not found.")
    if not to_member:
        raise ValueError(f"Receiver '{to_id}' not found.")

    # Security check: only the sender (from_member) or an admin/owner can create a transfer
    if requester_member_id:
        requester_uuid = uuid.UUID(requester_member_id)
        if from_member.id != requester_uuid:
            # Check if requester is admin/owner
            requester_member = await member_repo.get_by_id(requester_uuid)
            if not requester_member or requester_member.tenant_id != tenant_uuid or requester_member.role not in ("admin", "owner"):
                raise ValueError("Access denied: only the sender or admins/owners can create transfers.")

    created_by_uuid = from_member.id
    if created_by_id:
        created_by_member = await _resolve_member(member_repo, tenant_uuid, created_by_id)
        if not created_by_member:
            raise ValueError(f"Creator '{created_by_id}' not found.")
        created_by_uuid = created_by_member.id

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
    except ValueError as e:
        await db.rollback()
        raise ValueError(f"Transfer error: {e}")

    return ok(
        f"Transfer created: {from_member.name} -> {to_member.name}: {amount:,} VND",
        {
            "transfer_id": str(transfer.id),
            "from_name": from_member.name,
            "to_name": to_member.name,
            "amount": amount,
            "description": description,
            "status": transfer.status,
        },
    )


async def list_transfers(
    db: AsyncSession,
    tenant_id: str,
    status: str | None = None,
    from_name: str | None = None,
    to_name: str | None = None,
) -> dict:
    """List transfers for a tenant with optional filters."""
    repo = TransferRepo(db)
    member_repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    from_member_id = None
    to_member_id = None
    if from_name:
        m = await _resolve_member(member_repo, tenant_uuid, from_name)
        if m:
            from_member_id = m.id
    if to_name:
        m = await _resolve_member(member_repo, tenant_uuid, to_name)
        if m:
            to_member_id = m.id

    transfers = await repo.list_by_tenant(
        tenant_uuid, status=status, from_member_id=from_member_id, to_member_id=to_member_id,
    )

    members = await member_repo.get_by_tenant(tenant_uuid)
    member_names = {m.id: m.name for m in members}

    items = []
    for t in transfers:
        items.append({
            "id": str(t.id),
            "from_name": member_names.get(t.from_member_id, "Unknown"),
            "to_name": member_names.get(t.to_member_id, "Unknown"),
            "amount": t.amount,
            "description": t.description,
            "status": t.status,
        })

    return ok(
        f"{len(items)} transfer(s) found",
        {"transfers": items},
    )


async def delete_transfer(
    db: AsyncSession,
    tenant_id: str,
    transfer_id: str,
    requester_member_id: str | None = None,
) -> dict:
    """Delete a transfer and reverse balance changes. Requires admin/owner."""
    from app.services.balance import recalculate

    repo = TransferRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    transfer_uuid = uuid.UUID(transfer_id)

    transfer = await repo.get_by_id(transfer_uuid)
    if not transfer or transfer.tenant_id != tenant_uuid:
        raise ValueError("Transfer not found or access denied.")

    # Security check: only admin/owner can delete transfers
    if requester_member_id:
        from app.repositories.member_repo import MemberRepo
        member_repo = MemberRepo(db)
        requester_uuid = uuid.UUID(requester_member_id)
        requester = await member_repo.get_by_id(requester_uuid)
        if not requester or requester.tenant_id != tenant_uuid or requester.role not in ("admin", "owner"):
            raise ValueError("Access denied: only admins or owners can delete transfers.")

    affected_ids = set()
    if transfer.from_member_id:
        affected_ids.add(transfer.from_member_id)
    affected_ids.add(transfer.to_member_id)

    await db.delete(transfer)
    await db.flush()

    for mid in affected_ids:
        await recalculate(db, mid)

    await db.commit()

    return ok(
        "Transfer deleted and balances recalculated.",
        {"transfer_id": transfer_id, "deleted": True},
    )


async def get_debt_summary(db: AsyncSession, tenant_id: str) -> dict:
    """Get aggregated debt summary for the group."""
    from sqlalchemy import select, func
    from app.models.transfer import Transfer
    from app.models.tenant_member import TenantMember

    tenant_uuid = uuid.UUID(tenant_id)

    pending_stmt = select(
        func.count(Transfer.id),
        func.sum(Transfer.amount),
    ).where(
        Transfer.tenant_id == tenant_uuid,
        Transfer.status == "pending",
    )
    pending_result = await db.execute(pending_stmt)
    pending_count, pending_total = pending_result.one()

    progressing_stmt = select(
        func.count(Transfer.id),
        func.sum(Transfer.amount),
    ).where(
        Transfer.tenant_id == tenant_uuid,
        Transfer.status == "progressing",
    )
    progressing_result = await db.execute(progressing_stmt)
    progressing_count, progressing_total = progressing_result.one()

    members_stmt = select(TenantMember).where(TenantMember.tenant_id == tenant_uuid)
    members_result = await db.execute(members_stmt)
    members = list(members_result.scalars().all())
    total_owed = sum(abs(m.balance) for m in members if m.balance < 0)

    return ok(
        f"Pending: {pending_count or 0}, In progress: {progressing_count or 0}, Total owed: {total_owed:,} VND",
        {
            "pending": {"count": pending_count or 0, "total": pending_total or 0},
            "progressing": {"count": progressing_count or 0, "total": progressing_total or 0},
            "total_owed": total_owed,
        },
    )


async def update_transfer(
    db: AsyncSession,
    tenant_id: str,
    transfer_id: str,
    amount: int | None = None,
    description: str | None = None,
    status: str | None = None,
    requester_member_id: str | None = None,
) -> dict:
    """Update a transfer's amount, description, or status and recalculate affected balances."""
    from app.services.balance import recalculate

    repo = TransferRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    transfer_uuid = uuid.UUID(transfer_id)

    transfer = await repo.get_by_id(transfer_uuid)
    if not transfer or transfer.tenant_id != tenant_uuid:
        raise ValueError("Transfer not found or access denied.")

    # Security check: sender (from_member_id), receiver (to_member_id), or an admin/owner
    if requester_member_id:
        from app.repositories.member_repo import MemberRepo
        member_repo = MemberRepo(db)
        requester_uuid = uuid.UUID(requester_member_id)
        requester_member = await member_repo.get_by_id(requester_uuid)
        if not requester_member or requester_member.tenant_id != tenant_uuid:
            raise ValueError("Access denied: invalid member context.")

        is_sender = transfer.from_member_id == requester_uuid
        is_receiver = transfer.to_member_id == requester_uuid
        is_admin = requester_member.role in ("admin", "owner")

        if not (is_sender or is_receiver or is_admin):
            raise ValueError("Access denied: only the sender, receiver, or admins/owners can update transfers.")

    # We only allow updating manual transfers to avoid breaking automated batch settlement flows
    if transfer.source != "manual":
        raise ValueError("Only manual transfers can be updated.")

    if amount is not None:
        transfer.amount = amount
    if description is not None:
        transfer.description = description

    if status is not None:
        valid_statuses = {"pending", "progressing", "completed", "rejected", "cancelled"}
        if status not in valid_statuses:
            raise ValueError(f"Invalid status: {status}. Must be one of {valid_statuses}")
        transfer.status = status

    await db.flush()

    # Recalculate balances for both members
    affected_ids = set()
    if transfer.from_member_id:
        affected_ids.add(transfer.from_member_id)
    affected_ids.add(transfer.to_member_id)

    for mid in affected_ids:
        await recalculate(db, mid)

    await db.commit()

    return ok(
        f"Transfer {transfer_id} updated successfully.",
        {
            "transfer_id": str(transfer.id),
            "amount": transfer.amount,
            "description": transfer.description,
            "status": transfer.status,
        },
    )
