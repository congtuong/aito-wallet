"""The settlement tools: settle what the group owes, confirm and cancel batches.

The implementation is split by concern:

- ``_settlement_batches`` — the batches of transfers and their checks
- ``_settlement_bank`` — the bank details and the QR
- ``_settlement_debts`` — pairing the transfers into who-owes-whom
- ``_settlement_transfers`` — the transfers a net settlement creates

This module holds the tools themselves.
"""

import uuid
from datetime import UTC, datetime
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from courtpay_mcp.models.settlement import SettlementBatch
from courtpay_mcp.models.transfer import Transfer
from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.services.balance import recalculate
from courtpay_mcp.tools._bankqr import get_bank_name
from courtpay_mcp.tools._response import ok, fail
from courtpay_mcp.tools._settlement_bank import (
    _build_settlement_qr,
    _resolve_bank_details,
    _validate_bank_config_id,
)
from courtpay_mcp.tools._settlement_batches import _authorize_settlement_cancellation, _authorize_settlement_confirmation, _build_settlement_list_stmt, _check_confirmable_status, _complete_batch_transfers, _create_settlement_batch, _load_settlement_batch, _reuse_pending_batch, _serialize_settlement_batch
from courtpay_mcp.tools._settlement_transfers import (
    _create_net_settlement,  # noqa: F401  (re-exported for callers)
)
from courtpay_mcp.tools._settlement_debts import (
    _authorize_tenant_scope,
    _build_net_debt_stmt,
    _build_net_settlement_items,
    _create_net_settlement_batches,
    _filter_debts_by_scope,
    _get_pending_transfers,  # noqa: F401  (re-exported for callers)
    _group_pair_totals,
    _iter_unseen_pairs,
    _resolve_debt_source,
    _resolve_net_direction,
    _serialize_net_debt,
)

async def get_my_debts_by_creditor(db: AsyncSession, tenant_id: str) -> dict:
    """What the current member still owes, grouped by creditor.

    Only the member's own outgoing obligations: transfers from them that are
    pending / progressing / partially_paid, summed by leftover amount. What
    others owe them is not here; for the group's pairwise net use
    ``get_pairwise_debts``.
    """
    from courtpay_mcp.tenant_context import get_member_id

    tenant_uuid = uuid.UUID(tenant_id)
    member_uuid = uuid.UUID(get_member_id())

    # Sum remaining_amount (not full amount) so partially_paid transfers
    # are reported with their leftover debt, matching the UI's "remaining_debt".
    stmt = (
        select(
            Transfer.to_member_id,
            func.coalesce(
                func.sum(Transfer.amount - Transfer.paid_amount), 0
            ).label("total_amount"),
            func.count().label("transfer_count"),
        )
        .where(
            Transfer.tenant_id == tenant_uuid,
            Transfer.from_member_id == member_uuid,
            Transfer.status.in_(["pending", "progressing", "partially_paid"]),
        )
        .group_by(Transfer.to_member_id)
    )
    result = await db.execute(stmt)
    rows = result.all()

    pairs = []
    for row in rows:
        member = await db.get(TenantMember, row.to_member_id)
        pairs.append({
            "to_member_id": str(row.to_member_id),
            "to_member_name": member.name if member else "Unknown",
            "remaining_amount": row.total_amount,
            "transfer_count": row.transfer_count,
        })

    return ok(
        f"{len(pairs)} creditor(s) owed" if pairs else "This member owes nothing",
        {
            "total_remaining": sum(p["remaining_amount"] for p in pairs),
            "creditors": pairs,
        },
    )

async def settle_all_debts(
    db: AsyncSession,
    tenant_id: str,
    to_member_identifier: str,
    bank_config_id: str | None = None,
) -> dict:
    """Create or reuse a settlement batch for all debts to one creditor.

    Generates a VietQR for the total amount. Idempotent: if a pending batch
    already exists with the same transfers, returns it.
    """
    from courtpay_mcp.tenant_context import get_member_id

    tenant_uuid = uuid.UUID(tenant_id)
    from_member_uuid = uuid.UUID(get_member_id())

    bank_error = await _validate_bank_config_id(db, tenant_uuid, bank_config_id)
    if bank_error is not None:
        return bank_error

    # Resolve creditor and the debt owed to them.
    resolved = await _resolve_debt_source(
        db, tenant_uuid, to_member_identifier, from_member_uuid
    )
    if isinstance(resolved, dict):
        return resolved
    to_member, current_transfers, current_total = resolved

    # Check for existing pending batch
    batch = await _reuse_pending_batch(
        db, tenant_uuid, from_member_uuid, to_member.id, current_transfers, current_total,
    )

    created_batch = False
    if batch is None:
        batch = await _create_settlement_batch(
            db,
            tenant_uuid,
            from_member_uuid,
            to_member.id,
            current_transfers,
            current_total,
            bank_config_id,
        )
        created_batch = True

    # Resolve bank details for QR
    bank_details = await _resolve_bank_details(db, batch)
    if not bank_details:
        await db.rollback()
        return fail(
            f"Member '{to_member.name}' has no bank account configured. "
            "Ask them to set up bank info first."
        )

    # Build settlement QR with STL prefix
    transfer_content, qr_payload = _build_settlement_qr(batch, bank_details)
    from_member = await db.get(TenantMember, batch.from_member_id)

    if created_batch:
        from courtpay_mcp.services.notifications import notify_settlement_created

        await notify_settlement_created(db, batch)

    await db.commit()

    return ok(
        f"Settlement batch created: {format_vnd(batch.total_amount)} across {batch.transfer_count} transfers",
        _settlement_response_payload(
            batch,
            to_member,
            bank_details,
            transfer_content,
            qr_payload,
            from_member_name=from_member.name if from_member else None,
        ),
    )

async def confirm_settlement(
    db: AsyncSession,
    tenant_id: str,
    batch_id: str,
) -> dict:
    """Manually confirm a pending settlement batch (creditor/admin).

    Marks all linked transfers as completed and recalculates balances.
    """
    from courtpay_mcp.tenant_context import get_member_id

    tenant_uuid = uuid.UUID(tenant_id)
    batch_uuid = uuid.UUID(batch_id)
    member_uuid = uuid.UUID(get_member_id())

    batch = await _load_settlement_batch(db, tenant_uuid, batch_uuid)
    if batch is None:
        return fail("Settlement batch not found")

    status_envelope = _check_confirmable_status(batch)
    if status_envelope is not None:
        return status_envelope

    denial = await _authorize_settlement_confirmation(db, batch, member_uuid)
    if denial is not None:
        return denial

    # Complete all linked transfers (accept partially_paid too — final mark-as-paid).
    now = datetime.now(UTC)
    completed_count = _complete_batch_transfers(batch, now)

    batch.status = "paid"
    batch.paid_at = now
    paid_amount = batch.total_amount
    batch.paid_amount = paid_amount
    await db.flush()

    # Recalculate balances
    await recalculate(db, batch.from_member_id)
    await recalculate(db, batch.to_member_id)

    from courtpay_mcp.services.notifications import (
        notify_settlement_confirmed,
        revoke_for_target,
        settle_for_member,
    )

    await settle_for_member(db, member_uuid, "settlement", batch.id)
    await revoke_for_target(db, "settlement", batch.id)
    for transfer in batch.transfers:
        await revoke_for_target(db, "transfer", transfer.id)
    await notify_settlement_confirmed(
        db, batch, paid_amount, completed_count
    )
    await db.commit()

    return ok(
        f"Settlement confirmed: {completed_count} transfers completed",
        {
            "batch_id": str(batch.id),
            "status": batch.status,
            "total_amount": batch.total_amount,
            "completed_count": completed_count,
        },
    )

async def cancel_settlement(
    db: AsyncSession,
    tenant_id: str,
    batch_id: str,
    requester_member_id: str | None = None,
) -> dict:
    """Cancel a pending settlement batch."""
    tenant_uuid = uuid.UUID(tenant_id)
    batch_uuid = uuid.UUID(batch_id)

    batch = await _load_settlement_batch(db, tenant_uuid, batch_uuid)
    if batch is None:
        return fail("Settlement batch not found")

    if batch.status != "pending":
        return fail(f"Cannot cancel batch with status: {batch.status}")

    # Security check: only debtor (from_member) or admin/owner can cancel
    denial = await _authorize_settlement_cancellation(
        db, batch, tenant_uuid, requester_member_id
    )
    if denial is not None:
        return denial

    batch.status = "cancelled"
    from courtpay_mcp.services.notifications import revoke_for_target

    await revoke_for_target(db, "settlement", batch.id)
    await db.commit()

    return ok(
        "Settlement batch cancelled",
        {"batch_id": str(batch.id), "status": batch.status},
    )

async def list_settlements(
    db: AsyncSession,
    tenant_id: str,
    status: str | None = None,
) -> dict:
    """List settlement batches for the tenant."""
    tenant_uuid = uuid.UUID(tenant_id)

    stmt = _build_settlement_list_stmt(tenant_uuid, status)

    result = await db.execute(stmt)
    batches = list(result.scalars().all())

    items = []
    for b in batches:
        items.append(await _serialize_settlement_batch(db, b))

    return ok(
        f"{len(items)} settlement batch(es) found",
        {"settlements": items},
    )


async def get_pairwise_debts(db: AsyncSession, tenant_id: str) -> dict:
    """Pairwise net debts between each pair of members ("ai nợ ai").

    For each member pair, nets open transfers in both directions, counting
    pending / progressing / partially_paid only; a partially paid transfer
    contributes its leftover. Opposite directions cancel inside the pair, so
    the sum is pairwise net, not the total of open transfers.

    For the per-status total of open transfers use ``get_open_transfers_by_status``;
    ``bulk_create_net_settlements`` consumes these pairs and writes transfers.
    """
    tenant_uuid = uuid.UUID(tenant_id)

    stmt = _build_net_debt_stmt(tenant_uuid)
    result = await db.execute(stmt)
    rows = result.all()

    # Build pairwise net debts
    pair_totals = _group_pair_totals(rows)

    net_debts = []
    for a, b, ab_amount in _iter_unseen_pairs(pair_totals):
        direction = _resolve_net_direction(a, b, ab_amount, pair_totals.get((b, a), 0))
        if direction is None:
            continue
        from_id, to_id, net = direction

        from_member = await db.get(TenantMember, from_id)
        to_member = await db.get(TenantMember, to_id)

        net_debts.append(
            _serialize_net_debt(from_id, to_id, net, from_member, to_member)
        )

    return ok(
        f"{len(net_debts)} pairwise debt(s) found",
        {
            "definition": "pairwise_net_open_transfers",
            "total_amount": sum(d["net_amount"] for d in net_debts),
            "pairs": net_debts,
        },
    )

async def bulk_create_net_settlements(
    db: AsyncSession,
    tenant_id: str,
    scope: str,
    bank_config_id: str | None = None,
    requester_member_id: str | None = None,
) -> dict:
    """Create net settlement batches for all pairwise net debts.

    Args:
        scope: 'self' for current member's debts only, 'tenant' for all (admin only).
        bank_config_id: Optional bank config UUID.
        requester_member_id: Member ID of the requester (for auth check).
    """
    tenant_uuid = uuid.UUID(tenant_id)
    from courtpay_mcp.tenant_context import get_member_id

    scope = (scope or "").strip().lower()
    if scope not in ("self", "tenant"):
        return fail("scope must be 'self' or 'tenant'.")

    current_member_id = requester_member_id or get_member_id()
    member_uuid = uuid.UUID(current_member_id)
    if scope == "tenant":
        # Admin check
        denial = await _authorize_tenant_scope(db, tenant_uuid, member_uuid)
        if denial is not None:
            return denial

    bank_error = await _validate_bank_config_id(db, tenant_uuid, bank_config_id)
    if bank_error is not None:
        return bank_error

    simplified = await get_pairwise_debts(db, tenant_id)
    debts = simplified["data"]["pairs"]

    if not debts:
        return ok("No simplified debts to settle", {"batches": []})

    filtered = _filter_debts_by_scope(debts, scope, member_uuid)

    bank_config_uuid = uuid.UUID(bank_config_id) if bank_config_id else None

    batches = await _create_net_settlement_batches(
        db, tenant_uuid, filtered, member_uuid, bank_config_uuid
    )

    await db.commit()

    # Build response with QR payloads
    result_items = await _build_net_settlement_items(db, batches)

    return ok(
        f"Created {len(result_items)} net settlement batch(es)",
        {"batches": result_items},
    )

def _settlement_response_payload(
    batch: SettlementBatch,
    to_member: TenantMember,
    bank_details: dict,
    transfer_content: str,
    qr_payload: str,
    from_member_name: str | None = None,
) -> dict:
    """Build the response data payload for a settlement batch."""
    return {
        "batch_id": str(batch.id),
        "from_member_id": str(batch.from_member_id),
        "to_member_id": str(batch.to_member_id),
        "from_member_name": from_member_name,
        "to_member_name": to_member.name,
        "total_amount": batch.total_amount,
        "transfer_count": batch.transfer_count,
        "status": batch.status,
        "transfer_content": transfer_content,
        "bank_name": get_bank_name(bank_details["bank_bin"]),
        "bank_bin": bank_details["bank_bin"],
        "bank_account_number": bank_details["bank_account_number"],
        "bank_account_name": bank_details["bank_account_name"],
        "qr_payload": qr_payload,
    }

def format_vnd(amount: int) -> str:
    """Format VND amount with thousand separators."""
    return f"{amount:,} VND"
