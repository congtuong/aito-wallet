"""The debts between the members of a tenant.

Pairing the transfers into who-owes-whom, and netting them down to the
pairs that still owe each other money.
"""

import uuid
from collections.abc import Iterator
from typing import Any
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from courtpay_mcp.models.settlement import SettlementBatch
from courtpay_mcp.models.transfer import Transfer
from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.tools._response import fail
from courtpay_mcp.tools._settlement_transfers import _build_net_settlement_item, _create_net_settlement
from courtpay_mcp.tools._settlement_batches import _member_display_name

async def _resolve_debt_source(
    db: AsyncSession,
    tenant_uuid: uuid.UUID,
    to_member_identifier: str,
    from_member_uuid: uuid.UUID,
) -> tuple[Any, list[Any], int] | dict[str, Any]:
    """Resolve the creditor and the debt owed to them.

    Returns ``(to_member, current_transfers, current_total)``, or a
    ``fail()`` envelope when the creditor is unknown or has no pending debt.
    """
    to_member = await _resolve_member(db, tenant_uuid, to_member_identifier)
    if not to_member:
        return fail(f"Creditor '{to_member_identifier}' not found")

    # Snapshot current pending transfers (includes partially_paid).
    current_transfers = await _get_pending_transfers(
        db, tenant_uuid, from_member_uuid, to_member.id
    )
    if not current_transfers:
        return fail("No pending debts to settle")

    # Sum remaining_amount so partially_paid transfers are batched with their
    # leftover debt, not their full original amount.
    current_total = sum(t.amount - t.paid_amount for t in current_transfers)
    return to_member, current_transfers, current_total

def _build_net_debt_stmt(tenant_uuid: uuid.UUID) -> Any:
    """Build the query aggregating pending debt totals per member pair."""
    # Sum remaining_amount so a partially_paid transfer only contributes its
    # leftover debt to the pair's net total.
    return (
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

def _group_pair_totals(rows: list[Any]) -> dict[tuple[uuid.UUID, uuid.UUID], int]:
    """Group aggregated debt rows by (from_member, to_member)."""
    pair_totals: dict[tuple[uuid.UUID, uuid.UUID], int] = {}
    for row in rows:
        pair_totals[(row.from_member_id, row.to_member_id)] = row.total_amount
    return pair_totals

def _iter_unseen_pairs(
    pair_totals: dict[tuple[uuid.UUID, uuid.UUID], int],
) -> Iterator[tuple[uuid.UUID, uuid.UUID, int]]:
    """Yield each member pair once, skipping pairs already handled."""
    seen_pairs: set[tuple[uuid.UUID, uuid.UUID]] = set()
    for (a, b), ab_amount in pair_totals.items():
        if (a, b) in seen_pairs or (b, a) in seen_pairs:
            continue
        seen_pairs.add((a, b))
        yield a, b, ab_amount

def _resolve_net_direction(
    a: uuid.UUID,
    b: uuid.UUID,
    ab_amount: int,
    ba_amount: int,
) -> tuple[uuid.UUID, uuid.UUID, int] | None:
    """Return (from_id, to_id, net_amount) for a pair, or None when settled."""
    net = ab_amount - ba_amount
    if net == 0:
        return None
    from_id, to_id = (a, b) if net > 0 else (b, a)
    return from_id, to_id, abs(net)

def _serialize_net_debt(
    from_id: uuid.UUID,
    to_id: uuid.UUID,
    net: int,
    from_member: TenantMember | None,
    to_member: TenantMember | None,
) -> dict:
    """Map a net debt pair to its response dict."""
    return {
        "from_member_id": str(from_id),
        "to_member_id": str(to_id),
        "from_member_name": _member_display_name(from_member),
        "to_member_name": _member_display_name(to_member),
        "net_amount": net,
    }

def _filter_debts_by_scope(
    debts: list[dict],
    scope: str,
    member_uuid: uuid.UUID,
) -> list[dict]:
    """Restrict net debts to the current member when scope is 'self'."""
    if scope == "self":
        return [d for d in debts if d["from_member_id"] == str(member_uuid)]
    return debts

async def _authorize_tenant_scope(
    db: AsyncSession,
    member_uuid: uuid.UUID,
) -> dict | None:
    """Return a denial envelope when the member may not settle for the tenant."""
    requester = await db.get(TenantMember, member_uuid)
    if not requester or requester.role not in ("admin", "owner"):
        return fail("Only admins can create settlements for the entire tenant")
    return None

async def _build_net_settlement_items(
    db: AsyncSession,
    batches: list[SettlementBatch],
) -> list[dict]:
    """Build the response items (incl. QR payloads) for net settlement batches."""
    result_items = []
    for batch in batches:
        result_items.append(await _build_net_settlement_item(db, batch))
    return result_items

async def _create_net_settlement_batches(
    db: AsyncSession,
    tenant_uuid: uuid.UUID,
    debts: list[dict],
    member_uuid: uuid.UUID,
    bank_config_uuid: uuid.UUID | None,
) -> list[SettlementBatch]:
    """Create one net settlement batch per debt, skipping unresolvable ones."""
    batches = []
    for debt in debts:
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
    return batches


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
