"""MCP tools for batch debt settlement."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.settlement import SettlementBatch
from app.models.transfer import Transfer
from app.models.tenant_member import TenantMember
from app.models.bank_config import BankConfig
from app.services.balance import recalculate
from app.tools._bankqr import build_bank_qr_payload, get_bank_name
from app.tools._response import ok, fail


async def get_debt_pairs(db: AsyncSession, tenant_id: str) -> dict:
    """Get aggregated debts grouped by creditor for the current member."""
    from app.tenant_context import get_member_id

    tenant_uuid = uuid.UUID(tenant_id)
    member_uuid = uuid.UUID(get_member_id())

    stmt = (
        select(
            Transfer.to_member_id,
            func.coalesce(func.sum(Transfer.amount), 0).label("total_amount"),
            func.count().label("transfer_count"),
        )
        .where(
            Transfer.tenant_id == tenant_uuid,
            Transfer.from_member_id == member_uuid,
            Transfer.status.in_(["pending", "progressing"]),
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
            "total_amount": row.total_amount,
            "transfer_count": row.transfer_count,
        })

    return ok(
        f"{len(pairs)} debt pair(s) found",
        {"debt_pairs": pairs},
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
    from app.tenant_context import get_member_id

    tenant_uuid = uuid.UUID(tenant_id)
    from_member_uuid = uuid.UUID(get_member_id())

    # Resolve creditor
    to_member = await _resolve_member(db, tenant_uuid, to_member_identifier)
    if not to_member:
        return fail(f"Creditor '{to_member_identifier}' not found")

    # Snapshot current pending transfers
    current_transfers = await _get_pending_transfers(db, tenant_uuid, from_member_uuid, to_member.id)
    if not current_transfers:
        return fail("No pending debts to settle")

    current_total = sum(t.amount for t in current_transfers)
    current_ids = {t.id for t in current_transfers}

    # Check for existing pending batch
    existing = await _find_pending_batch(db, tenant_uuid, from_member_uuid, to_member.id)

    if existing is not None:
        linked_ids = {t.id for t in existing.transfers}
        if linked_ids == current_ids and existing.total_amount == current_total:
            batch = existing
        else:
            existing.status = "cancelled"
            await db.flush()
            batch = None
    else:
        batch = None

    if batch is None:
        # Resolve bank config
        bank_config_uuid = uuid.UUID(bank_config_id) if bank_config_id else None

        batch = SettlementBatch(
            tenant_id=tenant_uuid,
            from_member_id=from_member_uuid,
            to_member_id=to_member.id,
            total_amount=current_total,
            transfer_count=len(current_transfers),
            status="pending",
            bank_config_id=bank_config_uuid,
            created_by=from_member_uuid,
        )
        db.add(batch)
        try:
            await db.flush()
        except IntegrityError:
            # Concurrent request won the partial unique index race
            await db.rollback()
            winner = await _find_pending_batch(db, tenant_uuid, from_member_uuid, to_member.id)
            if winner is not None:
                batch = winner
            else:
                raise

        if batch.transfers is None or len(batch.transfers) == 0:
            # Link transfers (only if this is a freshly created batch without links)
            for t in current_transfers:
                await db.execute(
                    SettlementBatch.__table__.metadata.tables["settlement_batch_transfers"].insert().values(
                        settlement_batch_id=batch.id, transfer_id=t.id,
                    ),
                )
            await db.flush()
            await db.refresh(batch)

    # Resolve bank details for QR
    bank_details = await _resolve_bank_details(db, batch)
    if not bank_details:
        return fail(
            f"Member '{to_member.name}' has no bank account configured. "
            "Ask them to set up bank info first."
        )

    # Build settlement QR with STL prefix
    transfer_content = f"STL{batch.id.hex}"
    qr_payload = build_bank_qr_payload(
        bank_bin=bank_details["bank_bin"],
        bank_account_number=bank_details["bank_account_number"],
        amount=batch.total_amount,
        transfer_content=transfer_content,
        bank_account_name=bank_details["bank_account_name"],
    )

    await db.commit()

    return ok(
        f"Settlement batch created: {format_vnd(batch.total_amount)} across {batch.transfer_count} transfers",
        {
            "batch_id": str(batch.id),
            "from_member_id": str(batch.from_member_id),
            "to_member_id": str(batch.to_member_id),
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
        },
    )


async def confirm_settlement(
    db: AsyncSession,
    tenant_id: str,
    batch_id: str,
) -> dict:
    """Manually confirm a pending settlement batch (creditor/admin).

    Marks all linked transfers as completed and recalculates balances.
    """
    from app.tenant_context import get_member_id

    tenant_uuid = uuid.UUID(tenant_id)
    batch_uuid = uuid.UUID(batch_id)
    member_uuid = uuid.UUID(get_member_id())

    batch = await db.get(SettlementBatch, batch_uuid)
    if not batch or batch.tenant_id != tenant_uuid:
        return fail("Settlement batch not found")

    if batch.status == "paid":
        return ok("Batch already paid", {"batch_id": str(batch.id), "status": "paid"})

    if batch.status != "pending":
        return fail(f"Cannot confirm batch with status: {batch.status}")

    # Verify confirm access
    from app.models.tenant_member import TenantMember
    confirmer = await db.get(TenantMember, member_uuid)
    if (
        batch.to_member_id != member_uuid
        and confirmer.role not in ("admin", "owner")
    ):
        return fail("Only the creditor or an admin can confirm settlement")

    # Complete all linked transfers
    completed_count = 0
    now = datetime.now(UTC)
    for t in batch.transfers:
        if t.status == "completed":
            continue
        if t.status not in ("pending", "progressing"):
            continue
        t.status = "completed"
        t.completed_at = now
        completed_count += 1

    batch.status = "paid"
    batch.paid_at = now
    await db.flush()

    # Recalculate balances
    await recalculate(db, batch.from_member_id)
    await recalculate(db, batch.to_member_id)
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

    batch = await db.get(SettlementBatch, batch_uuid)
    if not batch or batch.tenant_id != tenant_uuid:
        return fail("Settlement batch not found")

    if batch.status != "pending":
        return fail(f"Cannot cancel batch with status: {batch.status}")

    # Security check: only debtor (from_member) or admin/owner can cancel
    if requester_member_id:
        requester_uuid = uuid.UUID(requester_member_id)
        if batch.from_member_id != requester_uuid:
            # Check if requester is admin/owner
            confirmer = await db.get(TenantMember, requester_uuid)
            if not confirmer or confirmer.tenant_id != tenant_uuid or confirmer.role not in ("admin", "owner"):
                return fail("Access denied: only the debtor or an admin can cancel settlement")

    batch.status = "cancelled"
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

    stmt = select(SettlementBatch).where(
        SettlementBatch.tenant_id == tenant_uuid,
    )
    if status:
        stmt = stmt.where(SettlementBatch.status == status)
    stmt = stmt.order_by(SettlementBatch.created_at.desc())

    result = await db.execute(stmt)
    batches = list(result.scalars().all())

    items = []
    for b in batches:
        from_member = await db.get(TenantMember, b.from_member_id)
        to_member = await db.get(TenantMember, b.to_member_id)
        items.append({
            "id": str(b.id),
            "from_member_name": from_member.name if from_member else "Unknown",
            "to_member_name": to_member.name if to_member else "Unknown",
            "total_amount": b.total_amount,
            "transfer_count": b.transfer_count,
            "status": b.status,
            "created_at": b.created_at.isoformat() if b.created_at else None,
            "paid_at": b.paid_at.isoformat() if b.paid_at else None,
        })

    return ok(
        f"{len(items)} settlement batch(es) found",
        {"settlements": items},
    )


# --- Helpers ---

async def _resolve_member(
    db: AsyncSession,
    tenant_uuid: uuid.UUID,
    identifier: str,
) -> TenantMember | None:
    """Resolve member by name or UUID within a tenant."""
    stmt = select(TenantMember).where(
        TenantMember.tenant_id == tenant_uuid,
        TenantMember.name.ilike(identifier),
    )
    result = await db.execute(stmt)
    member = result.scalar_one_or_none()
    if member:
        return member

    try:
        member_uuid = uuid.UUID(identifier)
        member = await db.get(TenantMember, member_uuid)
        if member and member.tenant_id == tenant_uuid:
            return member
    except ValueError:
        pass
    return None


async def _get_pending_transfers(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID,
    to_member_id: uuid.UUID,
) -> list[Transfer]:
    stmt = select(Transfer).where(
        Transfer.tenant_id == tenant_id,
        Transfer.from_member_id == from_member_id,
        Transfer.to_member_id == to_member_id,
        Transfer.status.in_(["pending", "progressing"]),
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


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


async def _resolve_bank_details(
    db: AsyncSession,
    batch: SettlementBatch,
) -> dict | None:
    """Resolve bank details for settlement QR.

    Priority: batch bank_config_id → tenant default bank_config → creditor's user bank info.
    """
    # 1. Explicit bank config
    if batch.bank_config_id:
        config = await db.get(BankConfig, batch.bank_config_id)
        if config:
            return {
                "bank_bin": config.bank_bin,
                "bank_account_number": config.bank_account_number,
                "bank_account_name": config.bank_account_name,
            }

    # 2. Tenant default bank config
    stmt = select(BankConfig).where(
        BankConfig.tenant_id == batch.tenant_id,
        BankConfig.is_default == True,
    )
    result = await db.execute(stmt)
    default_config = result.scalar_one_or_none()
    if default_config:
        return {
            "bank_bin": default_config.bank_bin,
            "bank_account_number": default_config.bank_account_number,
            "bank_account_name": default_config.bank_account_name,
        }

    # 3. Creditor's user bank info
    to_member = await db.get(TenantMember, batch.to_member_id)
    if to_member and to_member.user_id:
        from app.models.user import User
        user = await db.get(User, to_member.user_id)
        if user and all([user.bank_bin, user.bank_account_number, user.bank_account_name]):
            return {
                "bank_bin": user.bank_bin,
                "bank_account_number": user.bank_account_number,
                "bank_account_name": user.bank_account_name,
            }

    return None


def format_vnd(amount: int) -> str:
    """Format VND amount with thousand separators."""
    return f"{amount:,} VND"
