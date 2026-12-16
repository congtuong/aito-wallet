"""Reading an expense.

Listing the group's expenses and the detail of one.
"""

from __future__ import annotations

from collections import defaultdict
from courtpay_mcp.repositories.cash_out_repo import CashOutRepo
from courtpay_mcp.repositories.member_repo import MemberRepo
from courtpay_mcp.tools._response import fail, ok
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Any
import uuid
from courtpay_mcp.tools._expense_members import _resolve_member


async def list_expenses(
    db: AsyncSession,
    tenant_id: str,
    status: str | None = None,
    category: str | None = None,
    title_search: str | None = None,
    paid_by_name: str | None = None,
) -> dict[str, Any]:
    """List expenses for a tenant with optional filters."""
    repo = CashOutRepo(db)
    member_repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)

    paid_by_id = None
    if paid_by_name:
        m = await _resolve_member(member_repo, tenant_uuid, paid_by_name)
        if not m:
            return fail(f"Payer '{paid_by_name}' not found in this group.")
        paid_by_id = m.id

    cash_outs = await repo.list_by_tenant(
        tenant_uuid,
        status=status,
        category=category,
        title_search=title_search,
        paid_by=paid_by_id,
    )
    # Cancelled expenses are records, not spending: listing them by default
    # let a "chi tiêu gần đây" answer sum money the group never spent. They
    # are still returned when the caller asks for that status explicitly.
    if status is None:
        cash_outs = [co for co in cash_outs if co.status != "cancelled"]

    # Resolve member names for paid_by fields
    members = await member_repo.get_by_tenant(tenant_uuid)
    member_names = {m.id: m.name for m in members}

    expenses = [
        {
            "id": str(co.id),
            "title": co.title,
            "category": co.category,
            "total_amount": co.total_amount,
            "status": co.status,
            "paid_by_name": member_names.get(co.paid_by, "Unknown"),
            # Without a timestamp "khoản chi gần nhất" is a guess: the list
            # is newest-first, but the model could not see which row that was
            # and answered from a different expense.
            "created_at": co.created_at.isoformat() if co.created_at else None,
        }
        for co in cash_outs
    ]

    return ok(
        f"Listed {len(expenses)} expenses",
        {"expenses": expenses},
    )


def _build_line_item_details(line_items) -> list[dict]:
    """Build the line-item payload of an expense detail response."""
    return [
        {
            "description": li.description,
            "quantity": float(li.quantity),
            "unit_price": li.unit_price,
            "discount_amount": li.discount_amount,
            "amount": li.amount,
        }
        for li in line_items
    ]


def _aggregate_participant_totals(all_splits) -> dict[uuid.UUID, int]:
    """Sum the share amounts of every participant across all line splits."""
    participant_totals: dict[uuid.UUID, int] = defaultdict(int)
    for split in all_splits:
        participant_totals[split.member_id] += split.share_amount
    return participant_totals


def _build_shares_data(
    participant_totals: dict[uuid.UUID, int],
    member_names: dict,
) -> list[dict]:
    """Build the shares payload with member name resolution."""
    return [
        {
            "member_id": str(mid),
            "name": member_names.get(mid, "Unknown"),
            "amount": total,
        }
        for mid, total in participant_totals.items()
    ]


async def get_expense_detail(
    db: AsyncSession, tenant_id: str, cash_out_id: str
) -> dict[str, Any]:
    """Get detailed information about a specific expense.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string
        cash_out_id: CashOut UUID as string

    Returns:
        Structured response dict with expense detail
    """
    from sqlalchemy import select
    from courtpay_mcp.models.cash_out import CashOutLineItem, CashOutLineSplit

    repo = CashOutRepo(db)
    member_repo = MemberRepo(db)
    tenant_uuid = uuid.UUID(tenant_id)
    cash_out_uuid = uuid.UUID(cash_out_id)

    cash_out = await repo.get_by_id(cash_out_uuid)
    if not cash_out or cash_out.tenant_id != tenant_uuid:
        raise ValueError("Expense not found or access denied.")

    li_stmt = (
        select(CashOutLineItem)
        .where(CashOutLineItem.cash_out_id == cash_out_uuid)
        .order_by(CashOutLineItem.sort_order)
    )
    li_result = await db.execute(li_stmt)
    line_items = list(li_result.scalars().all())

    members = await member_repo.get_by_tenant(tenant_uuid)
    member_names = {m.id: m.name for m in members}

    # Get all splits for this cash out
    split_stmt = (
        select(CashOutLineSplit)
        .join(
            CashOutLineItem,
            CashOutLineItem.id == CashOutLineSplit.cash_out_line_item_id,
        )
        .where(CashOutLineItem.cash_out_id == cash_out_uuid)
    )
    split_result = await db.execute(split_stmt)
    all_splits = list(split_result.scalars().all())

    # Build line items list
    line_items_data = _build_line_item_details(line_items)

    # Aggregate participant shares
    participant_totals = _aggregate_participant_totals(all_splits)

    shares_data = _build_shares_data(participant_totals, member_names)
    voters, approvals_count, rejections_count = await repo.approval_state(cash_out_uuid)

    return ok(
        "Expense detail",
        {
            "id": str(cash_out.id),
            "title": cash_out.title,
            "category": cash_out.category,
            "total_amount": cash_out.total_amount,
            "status": cash_out.status,
            "paid_by_name": member_names.get(cash_out.paid_by, "Unknown"),
            "created_by_name": member_names.get(cash_out.created_by, "Unknown"),
            "notes": cash_out.notes,
            "created_at": cash_out.created_at.isoformat()
            if cash_out.created_at
            else None,
            "line_items": line_items_data,
            "shares": shares_data,
            "approvals_required": voters // 2 + 1 if voters else 0,
            "approvals_count": approvals_count,
            "rejections_count": rejections_count,
        },
    )
