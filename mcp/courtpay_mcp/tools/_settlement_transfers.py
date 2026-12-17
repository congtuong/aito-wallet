"""The transfers a net settlement creates.

The synthetic transfer that settles a pair, and the batches built from
those transfers.
"""

import uuid
from datetime import UTC, datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from courtpay_mcp.models.settlement import SettlementBatch, settlement_batch_transfers
from courtpay_mcp.models.transfer import Transfer
from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.services.balance import recalculate
from courtpay_mcp.tools._settlement_bank import _build_net_settlement_qr, _net_settlement_bank_fields, _resolve_bank_details
from courtpay_mcp.tools._settlement_batches import _member_display_name

async def _find_pair_pending_transfers(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID,
    to_member_id: uuid.UUID,
) -> list[Transfer]:
    """Return pending transfers between a pair in either direction."""
    stmt = select(Transfer).where(
        Transfer.tenant_id == tenant_id,
        Transfer.status.in_(["pending", "progressing", "partially_paid"]),
        (
            (Transfer.from_member_id == from_member_id) & (Transfer.to_member_id == to_member_id)
            | (Transfer.from_member_id == to_member_id) & (Transfer.to_member_id == from_member_id)
        ),
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())

def _mark_original_transfers_completed(
    original_transfers: list[Transfer],
    now: datetime,
) -> None:
    """Mark the original transfers as fully paid and tagged as net-settled."""
    for t in original_transfers:
        if t.status in ("pending", "progressing", "partially_paid"):
            t.status = "completed"
            t.paid_amount = t.amount
            t.completed_at = now
            if t.description:
                t.description = f"[Settled by net] {t.description}"
            else:
                t.description = "Settled by net settlement"

def _build_synthetic_transfer(
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID,
    to_member_id: uuid.UUID,
    net_amount: int,
    created_by: uuid.UUID,
) -> Transfer:
    """Build the synthetic transfer representing the net amount."""
    return Transfer(
        tenant_id=tenant_id,
        from_member_id=from_member_id,
        to_member_id=to_member_id,
        amount=net_amount,
        description="Net settlement",
        source="net_settlement",
        settlement_method="net_settlement",
        created_by=created_by,
        status="pending",
    )

def _build_net_settlement_batch(
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID,
    to_member_id: uuid.UUID,
    net_amount: int,
    created_by: uuid.UUID,
    bank_config_id: uuid.UUID | None,
) -> SettlementBatch:
    """Build the pending settlement batch for a net settlement."""
    return SettlementBatch(
        tenant_id=tenant_id,
        from_member_id=from_member_id,
        to_member_id=to_member_id,
        total_amount=net_amount,
        transfer_count=1,
        status="pending",
        bank_config_id=bank_config_id,
        created_by=created_by,
    )

async def _link_transfer_to_batch(
    db: AsyncSession,
    batch: SettlementBatch,
    transfer: Transfer,
) -> None:
    """Link a transfer to a settlement batch and refresh the batch."""
    await db.execute(
        settlement_batch_transfers.insert().values(
            settlement_batch_id=batch.id,
            transfer_id=transfer.id,
        ),
    )
    await db.flush()
    await db.refresh(batch)

async def _attach_member_names(
    db: AsyncSession,
    batch: SettlementBatch,
    from_member_id: uuid.UUID,
    to_member_id: uuid.UUID,
) -> None:
    """Attach the member display names used by the net settlement response."""
    from_member = await db.get(TenantMember, from_member_id)
    to_member = await db.get(TenantMember, to_member_id)
    batch.from_member_name = _member_display_name(from_member)
    batch.to_member_name = _member_display_name(to_member)

async def _build_net_settlement_item(
    db: AsyncSession,
    batch: SettlementBatch,
) -> dict:
    """Build the response item for one net settlement batch (incl. QR payload)."""
    bank_details = await _resolve_bank_details(db, batch)
    transfer_content, qr_payload = _build_net_settlement_qr(batch, bank_details)
    bank_name, bank_bin, bank_account_number, bank_account_name = (
        _net_settlement_bank_fields(bank_details)
    )

    return {
        "batch_id": str(batch.id),
        "from_member_name": batch.from_member_name,
        "to_member_name": batch.to_member_name,
        "total_amount": batch.total_amount,
        "transfer_count": batch.transfer_count,
        "status": batch.status,
        "transfer_content": transfer_content,
        "bank_name": bank_name,
        "bank_bin": bank_bin,
        "bank_account_number": bank_account_number,
        "bank_account_name": bank_account_name,
        "qr_payload": qr_payload,
    }

async def _create_net_settlement(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID,
    to_member_id: uuid.UUID,
    net_amount: int,
    created_by: uuid.UUID,
    bank_config_id: uuid.UUID | None = None,
) -> SettlementBatch | None:
    """Create a net settlement batch for a pair.

    1. Find all pending transfers between the pair (both directions).
    2. Mark ALL original transfers as completed.
    3. Create a synthetic transfer for the net amount.
    4. Create a settlement batch linking only the synthetic transfer.
    """
    if net_amount <= 0:
        return None

    # Find pending transfers in both directions (includes partially_paid).
    original_transfers = await _find_pair_pending_transfers(
        db, tenant_id, from_member_id, to_member_id
    )

    if not original_transfers:
        return None

    now = datetime.now(UTC)
    opposite_gross = sum(
        t.amount - (t.paid_amount or 0)
        for t in original_transfers
        if t.from_member_id == to_member_id and t.to_member_id == from_member_id
    )

    # Mark all originals as fully paid (paid_amount = amount).
    _mark_original_transfers_completed(original_transfers, now)

    # Create synthetic transfer for net amount
    synthetic = _build_synthetic_transfer(
        tenant_id, from_member_id, to_member_id, net_amount, created_by
    )
    db.add(synthetic)
    await db.flush()

    # Create settlement batch
    batch = _build_net_settlement_batch(
        tenant_id, from_member_id, to_member_id, net_amount, created_by, bank_config_id
    )
    db.add(batch)
    await db.flush()

    # Link synthetic transfer to batch
    await _link_transfer_to_batch(db, batch, synthetic)

    # Recalculate balances
    await recalculate(db, from_member_id)
    await recalculate(db, to_member_id)

    # The original obligations are settled by this batch; their review
    # actions must stop working and the creditor gets the net request.
    from courtpay_mcp.services.notifications import (
        notify_settlement_created,
        revoke_for_target,
    )

    for original in original_transfers:
        await revoke_for_target(db, "transfer", original.id)
    await notify_settlement_created(db, batch, offset_amount=opposite_gross)

    # Attach names for response building
    await _attach_member_names(db, batch, from_member_id, to_member_id)

    return batch
