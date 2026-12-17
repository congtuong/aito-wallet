"""MCP tools for transfer management."""

import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from courtpay_mcp.repositories.member_repo import MemberRepo
from courtpay_mcp.repositories.transfer_repo import TransferRepo
from courtpay_mcp.tools._authorization import is_tenant_admin, require_active_member
from courtpay_mcp.tools._member_resolver import _resolve_member
from courtpay_mcp.tools._response import fail, ok


def _is_admin_or_owner_member(member, tenant_uuid: uuid.UUID) -> bool:
    """Return True when the member is active in the tenant and has a staff role."""
    return is_tenant_admin(member, tenant_uuid)


async def _resolve_transfer_parties(
    member_repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    from_id: str,
    to_id: str,
):
    """Resolve the sender and receiver, raising when either is unknown."""
    from_member = await _resolve_member(member_repo, tenant_uuid, from_id)
    to_member = await _resolve_member(member_repo, tenant_uuid, to_id)

    if not from_member:
        raise ValueError(f"Sender '{from_id}' not found.")
    if not to_member:
        raise ValueError(f"Receiver '{to_id}' not found.")

    return from_member, to_member


async def _authorize_transfer_creation(
    member_repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    from_member,
    requester_member_id: str | None,
) -> None:
    """RBAC guard: only the sender or an admin/owner can create a transfer."""
    if not requester_member_id:
        return

    denial = "Access denied: only the sender or admins/owners can create transfers."
    requester_member = await require_active_member(
        member_repo, tenant_uuid, requester_member_id, denial
    )
    if from_member.id == requester_member.id:
        return
    if not is_tenant_admin(requester_member, tenant_uuid):
        raise ValueError(denial)


async def _resolve_creator_id(
    member_repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    created_by_id: str | None,
    fallback_id,
):
    """Resolve the explicit creator member, falling back to the sender."""
    if not created_by_id:
        return fallback_id

    created_by_member = await _resolve_member(member_repo, tenant_uuid, created_by_id)
    if not created_by_member:
        raise ValueError(f"Creator '{created_by_id}' not found.")
    return created_by_member.id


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

    from_member, to_member = await _resolve_transfer_parties(
        member_repo, tenant_uuid, from_id, to_id
    )

    # Security check: only the sender (from_member) or an admin/owner can create a transfer
    await _authorize_transfer_creation(
        member_repo, tenant_uuid, from_member, requester_member_id
    )

    created_by_uuid = await _resolve_creator_id(
        member_repo, tenant_uuid, created_by_id, from_member.id
    )

    try:
        transfer = await transfer_repo.create_and_update_balances(
            tenant_id=tenant_uuid,
            from_member_id=from_member.id,
            to_member_id=to_member.id,
            amount=amount,
            description=description,
            created_by=created_by_uuid,
            status="pending",
        )
        from courtpay_mcp.services.notifications import notify_transfer_created

        await notify_transfer_created(db, transfer)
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


async def _resolve_member_id(
    member_repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    member_identifier: str | None,
):
    """Resolve an optional member identifier into a member UUID (None when unresolved)."""
    if not member_identifier:
        return None

    member = await _resolve_member(member_repo, tenant_uuid, member_identifier)
    if member:
        return member.id
    return None


def _serialize_transfer(transfer, member_names: dict) -> dict:
    """Serialize a transfer row with resolved member names."""
    return {
        "id": str(transfer.id),
        "from_name": member_names.get(transfer.from_member_id, "Unknown"),
        "to_name": member_names.get(transfer.to_member_id, "Unknown"),
        "amount": transfer.amount,
        "description": transfer.description,
        "status": transfer.status,
    }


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

    from_member_id = await _resolve_member_id(member_repo, tenant_uuid, from_name)
    to_member_id = await _resolve_member_id(member_repo, tenant_uuid, to_name)

    # A name filter that does not resolve must fail, never fall back to the
    # unfiltered list. Otherwise "QR for Bob" (a typo / missing member) would
    # return every pending transfer and the agent could generate a QR for
    # each member instead of the one the user asked for.
    if from_name and from_member_id is None:
        return fail(f"Sender '{from_name}' not found in this group.")
    if to_name and to_member_id is None:
        return fail(f"Receiver '{to_name}' not found in this group.")

    transfers = await repo.list_by_tenant(
        tenant_uuid,
        status=status,
        from_member_id=from_member_id,
        to_member_id=to_member_id,
    )

    members = await member_repo.get_by_tenant(tenant_uuid)
    member_names = {m.id: m.name for m in members}

    items = [_serialize_transfer(t, member_names) for t in transfers]

    return ok(
        f"{len(items)} transfer(s) found",
        {"transfers": items},
    )


async def _authorize_transfer_delete(
    db: AsyncSession,
    tenant_uuid: uuid.UUID,
    requester_member_id: str | None,
) -> None:
    """RBAC guard: only admin/owner can delete transfers."""
    if not requester_member_id:
        return

    member_repo = MemberRepo(db)
    requester_uuid = uuid.UUID(requester_member_id)
    requester = await member_repo.get_by_id(requester_uuid)
    if not _is_admin_or_owner_member(requester, tenant_uuid):
        raise ValueError("Access denied: only admins or owners can delete transfers.")


def _collect_affected_member_ids(transfer) -> set:
    """Collect the member ids whose balances change for a transfer."""
    affected_ids = set()
    if transfer.from_member_id:
        affected_ids.add(transfer.from_member_id)
    affected_ids.add(transfer.to_member_id)
    return affected_ids


async def delete_transfer(
    db: AsyncSession,
    tenant_id: str,
    transfer_id: str,
    requester_member_id: str | None = None,
) -> dict:
    """Delete a transfer and reverse balance changes. Requires admin/owner."""
    from courtpay_mcp.services.balance import recalculate

    repo = TransferRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    transfer_uuid = uuid.UUID(transfer_id)

    transfer = await repo.get_by_id(transfer_uuid)
    if not transfer or transfer.tenant_id != tenant_uuid:
        raise ValueError("Transfer not found or access denied.")

    # Security check: only admin/owner can delete transfers
    await _authorize_transfer_delete(db, tenant_uuid, requester_member_id)

    affected_ids = _collect_affected_member_ids(transfer)
    from_member_id = transfer.from_member_id
    to_member_id = transfer.to_member_id

    from courtpay_mcp.services.notifications import (
        cancel_settlements_for_transfers,
        reconcile_pair_settlement,
    )

    await cancel_settlements_for_transfers(db, [transfer])
    await db.delete(transfer)
    await db.flush()

    for mid in affected_ids:
        await recalculate(db, mid)

    await reconcile_pair_settlement(
        db, tenant_uuid, from_member_id, to_member_id
    )
    await db.commit()

    return ok(
        "Transfer deleted and balances recalculated.",
        {"transfer_id": transfer_id, "deleted": True},
    )


async def _count_transfers_by_status(
    db: AsyncSession, tenant_uuid: uuid.UUID, status: str
):
    """Return the (count, remaining amount) of transfers in a given status.

    ``amount - paid_amount`` is the leftover debt, so a partially paid
    transfer contributes what is still owed rather than its original size.
    """
    from sqlalchemy import select, func
    from courtpay_mcp.models.transfer import Transfer

    stmt = select(
        func.count(Transfer.id),
        func.sum(Transfer.amount - Transfer.paid_amount),
    ).where(
        Transfer.tenant_id == tenant_uuid,
        Transfer.status == status,
    )
    result = await db.execute(stmt)
    count, total = result.one()
    return count or 0, total or 0


async def get_open_transfers_by_status(db: AsyncSession, tenant_id: str) -> dict:
    """Open transfer amounts per status: what is still on the table, not yet cleared.

    Counts and left-over amounts of pending / progressing / partially_paid
    transfers, summed per status. This is per-transfer gross: a pair with
    transfers in both directions shows twice here and once, netted, in
    ``get_pairwise_debts``.
    """
    tenant_uuid = uuid.UUID(tenant_id)

    pending_count, pending_total = await _count_transfers_by_status(
        db, tenant_uuid, "pending"
    )
    progressing_count, progressing_total = await _count_transfers_by_status(
        db, tenant_uuid, "progressing"
    )
    # Partially paid transfers still hold leftover debt; leaving them out made
    # the summary count a 100k debt as zero.
    partially_count, partially_total = await _count_transfers_by_status(
        db, tenant_uuid, "partially_paid"
    )

    total_open = pending_total + progressing_total + partially_total

    return ok(
        f"Pending: {pending_count}, In progress: {progressing_count}, "
        f"Partially paid: {partially_count}, Total open: {total_open:,} VND",
        {
            "pending": {"count": pending_count, "total": pending_total},
            "progressing": {"count": progressing_count, "total": progressing_total},
            "partially_paid": {"count": partially_count, "total": partially_total},
            "total_open": total_open,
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
    from courtpay_mcp.services.balance import recalculate

    repo = TransferRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    transfer_uuid = uuid.UUID(transfer_id)

    transfer = await repo.get_by_id(transfer_uuid)
    if not transfer or transfer.tenant_id != tenant_uuid:
        raise ValueError("Transfer not found or access denied.")

    # Security check: the sender may edit the description, the receiver may
    # approve/refuse, and only an admin/owner may change the amount or any
    # other status.
    await _authorize_transfer_update(
        db, transfer, tenant_uuid, requester_member_id, amount=amount, status=status
    )

    # We only allow updating manual transfers to avoid breaking automated batch settlement flows
    if transfer.source != "manual":
        raise ValueError("Only manual transfers can be updated.")

    old_status = transfer.status
    old_amount = transfer.amount
    _apply_transfer_updates(transfer, amount, description, status)

    await db.flush()

    # Recalculate balances for both members
    affected_ids = _collect_affected_member_ids(transfer)

    for mid in affected_ids:
        await recalculate(db, mid)

    from courtpay_mcp.services.notifications import (
        OPEN_TRANSFER_STATUSES,
        cancel_settlements_for_transfers,
        notify_payment_review_requested,
        reconcile_pair_settlement,
        revoke_for_target,
        settle_for_member,
        transfer_review_sender_name,
    )

    amount_changed = old_amount != transfer.amount
    status_changed = old_status != transfer.status
    if transfer.status not in OPEN_TRANSFER_STATUSES:
        await cancel_settlements_for_transfers(db, [transfer])
        if requester_member_id:
            await settle_for_member(
                db, uuid.UUID(requester_member_id), "transfer", transfer.id
            )
        await reconcile_pair_settlement(
            db, tenant_uuid, transfer.from_member_id, transfer.to_member_id
        )
    else:
        if amount_changed:
            await cancel_settlements_for_transfers(db, [transfer])
            await reconcile_pair_settlement(
                db, tenant_uuid, transfer.from_member_id, transfer.to_member_id
            )
        if transfer.status == "progressing" and (
            old_status != "progressing" or amount_changed
        ):
            await revoke_for_target(db, "transfer", transfer.id)
            sender_name = await transfer_review_sender_name(db, transfer)
            await notify_payment_review_requested(db, transfer, sender_name)
        elif status_changed:
            await revoke_for_target(db, "transfer", transfer.id)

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


# --- Helpers ---


async def _authorize_transfer_update(
    db: AsyncSession,
    transfer,
    tenant_uuid: uuid.UUID,
    requester_member_id: str | None,
    *,
    amount: int | None,
    status: str | None,
) -> None:
    """RBAC guard for a transfer update.

    The amount and every status transition move money between two people, so
    they need an admin/owner — except the receiver's approval or refusal of a
    pending/progressing transfer. The payer can only edit the description and
    must ask for a review instead of settling the debt themselves.
    """
    if not requester_member_id:
        raise ValueError("Access denied: missing member context.")

    member_repo = MemberRepo(db)
    requester_uuid = uuid.UUID(requester_member_id)
    requester_member = await member_repo.get_by_id(requester_uuid)
    if not requester_member or requester_member.tenant_id != tenant_uuid:
        raise ValueError("Access denied: invalid member context.")

    if _is_admin_or_owner_member(requester_member, tenant_uuid):
        return

    is_sender = transfer.from_member_id == requester_uuid
    is_receiver = transfer.to_member_id == requester_uuid
    if not (is_sender or is_receiver):
        raise ValueError(
            "Access denied: only the sender, receiver, or admins/owners can update transfers."
        )

    if amount is not None:
        raise ValueError(
            "Access denied: only admins/owners can change a transfer amount."
        )

    if status is not None:
        # A topup has no sender: ``to_member_id`` is the member who paid into
        # the group, so only an admin may settle it.
        if transfer.from_member_id is None:
            raise ValueError("Access denied: only an admin can settle a topup transfer.")
        if not is_receiver:
            raise ValueError(
                "Access denied: only the receiver can approve or refuse a transfer. "
                "The payer can request a review instead."
            )
        if transfer.status not in ("pending", "progressing"):
            raise ValueError(
                f"Cannot {status} a transfer with status: {transfer.status}"
            )
        if status not in ("completed", "rejected"):
            raise ValueError(
                "Access denied: the receiver may only approve (completed) or "
                f"refuse (rejected) a transfer, not set {status}."
            )


def _apply_transfer_updates(
    transfer,
    amount: int | None,
    description: str | None,
    status: str | None,
) -> None:
    """Apply amount/description/status changes to a transfer."""
    if amount is not None:
        transfer.amount = amount
    if description is not None:
        transfer.description = description

    if status is not None:
        valid_statuses = {
            "pending",
            "progressing",
            "completed",
            "rejected",
            "cancelled",
        }
        if status not in valid_statuses:
            raise ValueError(
                f"Invalid status: {status}. Must be one of {valid_statuses}"
            )
        transfer.status = status
