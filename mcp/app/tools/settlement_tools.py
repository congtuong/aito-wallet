"""MCP tools for batch debt settlement."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.settlement import SettlementBatch, settlement_batch_transfers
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

    # Snapshot current pending transfers (includes partially_paid).
    current_transfers = await _get_pending_transfers(db, tenant_uuid, from_member_uuid, to_member.id)
    if not current_transfers:
        return fail("No pending debts to settle")

    # Sum remaining_amount so partially_paid transfers are batched with their
    # leftover debt, not their full original amount.
    current_total = sum(t.amount - t.paid_amount for t in current_transfers)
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

        # Refresh with selectinload so the transfers relationship is populated
        # for both freshly created and existing batches (avoids async lazy-load).
        from sqlalchemy.orm import selectinload
        await db.refresh(batch, attribute_names=["transfers"])

        if not batch.transfers:
            # Link transfers (only if this is a freshly created batch without links)
            for t in current_transfers:
                await db.execute(
                    SettlementBatch.__table__.metadata.tables["settlement_batch_transfers"].insert().values(
                        settlement_batch_id=batch.id, transfer_id=t.id,
                    ),
                )
            await db.flush()
            await db.refresh(batch, attribute_names=["transfers"])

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

    # Complete all linked transfers (accept partially_paid too — final mark-as-paid).
    completed_count = 0
    now = datetime.now(UTC)
    for t in batch.transfers:
        if t.status == "completed":
            continue
        if t.status not in ("pending", "progressing", "partially_paid"):
            continue
        t.status = "completed"
        t.paid_amount = t.amount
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
    """Return pending, progressing, and partially_paid transfers between two members.

    Partially_paid transfers still owe the receiver money, so they belong in
    any settlement batch for that pair.
    """
    stmt = select(Transfer).where(
        Transfer.tenant_id == tenant_id,
        Transfer.from_member_id == from_member_id,
        Transfer.to_member_id == to_member_id,
        Transfer.status.in_(["pending", "progressing", "partially_paid"]),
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


async def get_simplified_debts(db: AsyncSession, tenant_id: str) -> dict:
    """Get pairwise net debts (simplified debts) for the tenant.

    For each member pair, computes net pending debt by summing all pending
    transfers in both directions and returning the difference.
    """
    tenant_uuid = uuid.UUID(tenant_id)

    # Sum remaining_amount so a partially_paid transfer only contributes its
    # leftover debt to the pair's net total.
    stmt = (
        select(
            Transfer.from_member_id,
            Transfer.to_member_id,
            func.coalesce(
                func.sum(Transfer.amount - Transfer.paid_amount), 0
            ).label("total_amount"),
        )
        .where(
            Transfer.tenant_id == tenant_uuid,
            Transfer.from_member_id.is_not(None),
            Transfer.status.in_(["pending", "progressing", "partially_paid"]),
        )
        .group_by(Transfer.from_member_id, Transfer.to_member_id)
    )
    result = await db.execute(stmt)
    rows = result.all()

    # Build pairwise net debts
    pair_totals: dict[tuple[uuid.UUID, uuid.UUID], int] = {}
    for row in rows:
        pair_totals[(row.from_member_id, row.to_member_id)] = row.total_amount

    net_debts = []
    seen_pairs = set()
    for (a, b), ab_amount in pair_totals.items():
        if (a, b) in seen_pairs or (b, a) in seen_pairs:
            continue
        seen_pairs.add((a, b))

        ba_amount = pair_totals.get((b, a), 0)
        net = ab_amount - ba_amount

        if net == 0:
            continue

        from_id, to_id = (a, b) if net > 0 else (b, a)
        net = abs(net)

        from_member = await db.get(TenantMember, from_id)
        to_member = await db.get(TenantMember, to_id)

        net_debts.append({
            "from_member_id": str(from_id),
            "to_member_id": str(to_id),
            "from_member_name": from_member.name if from_member else "Unknown",
            "to_member_name": to_member.name if to_member else "Unknown",
            "net_amount": net,
        })

    return ok(
        f"{len(net_debts)} simplified debt pair(s) found",
        {"simplified_debts": net_debts},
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
    from app.tenant_context import get_member_id

    member_uuid = uuid.UUID(get_member_id())
    if scope == "tenant":
        # Admin check
        requester = await db.get(TenantMember, member_uuid)
        if not requester or requester.role not in ("admin", "owner"):
            return fail("Only admins can create settlements for the entire tenant")

    simplified = await get_simplified_debts(db, tenant_id)
    debts = simplified["data"]["simplified_debts"]

    if not debts:
        return ok("No simplified debts to settle", {"batches": []})

    filtered = debts
    if scope == "self":
        filtered = [d for d in debts if d["from_member_id"] == str(member_uuid)]

    bank_config_uuid = uuid.UUID(bank_config_id) if bank_config_id else None
    batches = []

    for debt in filtered:
        batch = await _create_net_settlement(
            db,
            tenant_uuid,
            uuid.UUID(debt["from_member_id"]),
            uuid.UUID(debt["to_member_id"]),
            debt["net_amount"],
            member_uuid,
            bank_config_uuid,
        )
        if batch:
            batches.append(batch)

    await db.commit()

    # Build response with QR payloads
    result_items = []
    for batch in batches:
        bank_details = await _resolve_bank_details(db, batch)
        transfer_content = f"STL{batch.id.hex}"
        qr_payload = None
        if bank_details:
            qr_payload = build_bank_qr_payload(
                bank_bin=bank_details["bank_bin"],
                bank_account_number=bank_details["bank_account_number"],
                amount=batch.total_amount,
                transfer_content=transfer_content,
                bank_account_name=bank_details["bank_account_name"],
            )

        result_items.append({
            "batch_id": str(batch.id),
            "from_member_name": batch.from_member_name,
            "to_member_name": batch.to_member_name,
            "total_amount": batch.total_amount,
            "transfer_count": batch.transfer_count,
            "status": batch.status,
            "transfer_content": transfer_content,
            "bank_name": get_bank_name(bank_details["bank_bin"]) if bank_details else None,
            "bank_bin": bank_details["bank_bin"] if bank_details else None,
            "bank_account_number": bank_details["bank_account_number"] if bank_details else None,
            "bank_account_name": bank_details["bank_account_name"] if bank_details else None,
            "qr_payload": qr_payload,
        })

    return ok(
        f"Created {len(result_items)} net settlement batch(es)",
        {"batches": result_items},
    )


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
    stmt = select(Transfer).where(
        Transfer.tenant_id == tenant_id,
        Transfer.status.in_(["pending", "progressing", "partially_paid"]),
        (
            (Transfer.from_member_id == from_member_id) & (Transfer.to_member_id == to_member_id)
            | (Transfer.from_member_id == to_member_id) & (Transfer.to_member_id == from_member_id)
        ),
    )
    result = await db.execute(stmt)
    original_transfers = list(result.scalars().all())

    if not original_transfers:
        return None

    now = datetime.now(UTC)

    # Mark all originals as fully paid (paid_amount = amount).
    for t in original_transfers:
        if t.status in ("pending", "progressing", "partially_paid"):
            t.status = "completed"
            t.paid_amount = t.amount
            t.completed_at = now
            if t.description:
                t.description = f"[Settled by net] {t.description}"
            else:
                t.description = "Settled by net settlement"

    # Create synthetic transfer for net amount
    synthetic = Transfer(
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
    db.add(synthetic)
    await db.flush()

    # Create settlement batch
    batch = SettlementBatch(
        tenant_id=tenant_id,
        from_member_id=from_member_id,
        to_member_id=to_member_id,
        total_amount=net_amount,
        transfer_count=1,
        status="pending",
        bank_config_id=bank_config_id,
        created_by=created_by,
    )
    db.add(batch)
    await db.flush()

    # Link synthetic transfer to batch
    await db.execute(
        settlement_batch_transfers.insert().values(
            settlement_batch_id=batch.id,
            transfer_id=synthetic.id,
        ),
    )
    await db.flush()
    await db.refresh(batch)

    # Recalculate balances
    await recalculate(db, from_member_id)
    await recalculate(db, to_member_id)

    # Attach names for response building
    from_member = await db.get(TenantMember, from_member_id)
    to_member = await db.get(TenantMember, to_member_id)
    batch.from_member_name = from_member.name if from_member else "Unknown"
    batch.to_member_name = to_member.name if to_member else "Unknown"

    return batch


def format_vnd(amount: int) -> str:
    """Format VND amount with thousand separators."""
    return f"{amount:,} VND"
