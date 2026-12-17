"""The settlement batches of a tenant.

Creating a batch of transfers that settle what a group owes, and the
checks that decide whether a batch may be confirmed or cancelled.
"""

import uuid
from datetime import datetime
from typing import Any
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from courtpay_mcp.models.settlement import SettlementBatch
from courtpay_mcp.models.transfer import Transfer
from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.tools._authorization import STAFF_ROLES
from courtpay_mcp.tools._response import ok, fail

async def _load_settlement_batch(
    db: AsyncSession,
    tenant_uuid: uuid.UUID,
    batch_uuid: uuid.UUID,
) -> SettlementBatch | None:
    """Load a settlement batch scoped to the tenant, or None."""
    batch = await db.get(SettlementBatch, batch_uuid)
    if not batch or batch.tenant_id != tenant_uuid:
        return None
    return batch

def _check_confirmable_status(batch: SettlementBatch) -> dict | None:
    """Return an error envelope when the batch status forbids confirmation."""
    if batch.status == "paid":
        return ok("Batch already paid", {"batch_id": str(batch.id), "status": "paid"})
    if batch.status != "pending":
        return fail(f"Cannot confirm batch with status: {batch.status}")
    return None

async def _authorize_settlement_confirmation(
    db: AsyncSession,
    batch: SettlementBatch,
    member_uuid: uuid.UUID,
) -> dict | None:
    """Return a denial envelope when the member may not confirm the batch."""
    confirmer = await db.get(TenantMember, member_uuid)
    if (
        not confirmer
        or confirmer.tenant_id != batch.tenant_id
        or confirmer.archived_at is not None
    ):
        return fail("Only the creditor or an admin can confirm settlement")
    if (
        batch.to_member_id != member_uuid
        and confirmer.role not in STAFF_ROLES
    ):
        return fail("Only the creditor or an admin can confirm settlement")
    return None

def _complete_batch_transfers(batch: SettlementBatch, now: datetime) -> int:
    """Mark every linkable transfer of the batch as completed; return the count."""
    completed_count = 0
    for t in batch.transfers:
        if t.status == "completed":
            continue
        if t.status not in ("pending", "progressing", "partially_paid"):
            continue
        t.status = "completed"
        t.paid_amount = t.amount
        t.completed_at = now
        completed_count += 1
    return completed_count

async def _is_tenant_admin(
    db: AsyncSession,
    member_uuid: uuid.UUID,
    tenant_uuid: uuid.UUID,
) -> bool:
    """Check whether a member is an admin/owner of the tenant."""
    member = await db.get(TenantMember, member_uuid)
    if (
        not member
        or member.tenant_id != tenant_uuid
        or member.archived_at is not None
    ):
        return False
    return member.role in STAFF_ROLES

async def _authorize_settlement_cancellation(
    db: AsyncSession,
    batch: SettlementBatch,
    tenant_uuid: uuid.UUID,
    requester_member_id: str | None,
) -> dict | None:
    """Return a denial envelope when the requester may not cancel the batch."""
    if not requester_member_id:
        return fail("Access denied: only the debtor or an admin can cancel settlement")
    requester_uuid = uuid.UUID(requester_member_id)
    requester = await db.get(TenantMember, requester_uuid)
    if (
        requester
        and requester.tenant_id == tenant_uuid
        and requester.archived_at is None
        and batch.from_member_id == requester_uuid
    ):
        return None
    if not await _is_tenant_admin(db, requester_uuid, tenant_uuid):
        return fail("Access denied: only the debtor or an admin can cancel settlement")
    return None

def _build_settlement_list_stmt(
    tenant_uuid: uuid.UUID,
    status: str | None,
) -> Any:
    """Build the settlement listing query with an optional status filter."""
    stmt = select(SettlementBatch).where(
        SettlementBatch.tenant_id == tenant_uuid,
    )
    if status:
        stmt = stmt.where(SettlementBatch.status == status)
    return stmt.order_by(SettlementBatch.created_at.desc())

def _member_display_name(member: TenantMember | None) -> str:
    """Return the member name, or 'Unknown' when the member is missing."""
    return member.name if member else "Unknown"

def _iso_or_none(value: datetime | None) -> str | None:
    """Return an ISO timestamp string, or None when the value is missing."""
    return value.isoformat() if value else None

async def _serialize_settlement_batch(
    db: AsyncSession,
    batch: SettlementBatch,
) -> dict:
    """Map a settlement batch row to its response dict."""
    from_member = await db.get(TenantMember, batch.from_member_id)
    to_member = await db.get(TenantMember, batch.to_member_id)
    return {
        "id": str(batch.id),
        "from_member_name": _member_display_name(from_member),
        "to_member_name": _member_display_name(to_member),
        "total_amount": batch.total_amount,
        "transfer_count": batch.transfer_count,
        "status": batch.status,
        "created_at": _iso_or_none(batch.created_at),
        "paid_at": _iso_or_none(batch.paid_at),
    }

async def _find_pending_batch(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID,
    to_member_id: uuid.UUID,
) -> SettlementBatch | None:
    stmt = select(SettlementBatch).where(
        SettlementBatch.tenant_id == tenant_id,
        SettlementBatch.from_member_id == from_member_id,
        SettlementBatch.to_member_id == to_member_id,
        SettlementBatch.status == "pending",
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()

async def _reuse_pending_batch(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID,
    to_member_id: uuid.UUID,
    current_transfers: list[Transfer],
    current_total: int,
) -> SettlementBatch | None:
    """Return a matching pending batch, cancelling a stale one if needed."""
    existing = await _find_pending_batch(db, tenant_id, from_member_id, to_member_id)
    if existing is None:
        return None

    linked_ids = {t.id for t in existing.transfers}
    current_ids = {t.id for t in current_transfers}
    if _batch_matches_current(existing, linked_ids, current_ids, current_total):
        return existing

    existing.status = "cancelled"
    from courtpay_mcp.services.notifications import revoke_for_target

    await revoke_for_target(db, "settlement", existing.id)
    await db.flush()
    return None

def _batch_matches_current(
    existing: SettlementBatch,
    linked_ids: set,
    current_ids: set,
    current_total: int,
) -> bool:
    """True when the pending batch already covers the current transfers."""
    return linked_ids == current_ids and existing.total_amount == current_total

async def _create_settlement_batch(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID,
    to_member_id: uuid.UUID,
    current_transfers: list[Transfer],
    current_total: int,
    bank_config_id: str | None,
) -> SettlementBatch:
    """Create a new pending settlement batch and link its transfers."""
    # Resolve bank config
    bank_config_uuid = uuid.UUID(bank_config_id) if bank_config_id else None

    batch = SettlementBatch(
        tenant_id=tenant_id,
        from_member_id=from_member_id,
        to_member_id=to_member_id,
        total_amount=current_total,
        transfer_count=len(current_transfers),
        status="pending",
        bank_config_id=bank_config_uuid,
        created_by=from_member_id,
    )
    db.add(batch)
    batch = await _flush_new_batch(
        db, batch, tenant_id, from_member_id, to_member_id
    )

    # Refresh with selectinload so the transfers relationship is populated
    # for both freshly created and existing batches (avoids async lazy-load).
    await db.refresh(batch, attribute_names=["transfers"])

    if not batch.transfers:
        # Link transfers (only if this is a freshly created batch without links)
        await _link_transfers_to_batch(db, batch, current_transfers)

    return batch

async def _flush_new_batch(
    db: AsyncSession,
    batch: SettlementBatch,
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID,
    to_member_id: uuid.UUID,
) -> SettlementBatch:
    """Flush a new batch, reusing the winner of a concurrent unique-index race."""
    try:
        await db.flush()
    except IntegrityError:
        # Concurrent request won the partial unique index race
        await db.rollback()
        winner = await _find_pending_batch(db, tenant_id, from_member_id, to_member_id)
        if winner is None:
            raise
        return winner
    return batch

async def _link_transfers_to_batch(
    db: AsyncSession,
    batch: SettlementBatch,
    current_transfers: list[Transfer],
) -> None:
    """Link the given transfers to the batch and refresh its relationship."""
    for t in current_transfers:
        await db.execute(
            SettlementBatch.__table__.metadata.tables["settlement_batch_transfers"].insert().values(
                settlement_batch_id=batch.id, transfer_id=t.id,
            ),
        )
    await db.flush()
    await db.refresh(batch, attribute_names=["transfers"])
