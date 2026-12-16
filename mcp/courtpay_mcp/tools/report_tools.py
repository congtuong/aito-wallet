"""MCP tools for reporting."""
import uuid
from collections import defaultdict
from datetime import date
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from courtpay_mcp.models.cash_out import CashOut
from courtpay_mcp.models.transfer import Transfer
from courtpay_mcp.tools._response import ok


async def get_summary(db: AsyncSession, tenant_id: str) -> dict:
    """Get summary report with totals by category."""
    tenant_uuid = uuid.UUID(tenant_id)

    stmt_topups = select(func.sum(Transfer.amount)).where(
        Transfer.tenant_id == tenant_uuid,
        Transfer.from_member_id.is_(None),
        Transfer.status == "completed",
    )
    result_topups = await db.execute(stmt_topups)
    total_topups = result_topups.scalar() or 0

    stmt_cash_outs = select(func.sum(CashOut.total_amount)).where(
        CashOut.tenant_id == tenant_uuid,
        CashOut.status == "closed",
    )
    result_cash_outs = await db.execute(stmt_cash_outs)
    total_cash_outs = result_cash_outs.scalar() or 0

    # Completed member-to-member transfers only: topups are already counted in
    # total_topups, and pending/cancelled transfers are not money moved yet.
    stmt_transfers = select(func.sum(Transfer.amount)).where(
        Transfer.tenant_id == tenant_uuid,
        Transfer.from_member_id.isnot(None),
        Transfer.status == "completed",
    )
    result_transfers = await db.execute(stmt_transfers)
    total_transfers = result_transfers.scalar() or 0

    # Cash outs that are not closed yet: real spending the group committed to
    # but the settlement flow has not turned into transfers. Without this the
    # summary said "Cash outs: 0" on a tenant holding 1.4M of open expenses,
    # and the model answered "tổng chi tiêu 0 VND".
    stmt_open = select(
        func.coalesce(func.sum(CashOut.total_amount), 0),
        func.count(CashOut.id),
    ).where(
        CashOut.tenant_id == tenant_uuid,
        CashOut.status.notin_(("closed", "cancelled")),
    )
    open_total, open_count = (await db.execute(stmt_open)).one()
    total_cash_outs_unsettled = int(open_total or 0)
    cash_outs_unsettled_count = int(open_count or 0)

    stmt_categories = (
        select(
            CashOut.category,
            func.sum(CashOut.total_amount).label("total_amount"),
            func.count(CashOut.id).label("count"),
        )
        .where(CashOut.tenant_id == tenant_uuid, CashOut.status == "closed")
        .group_by(CashOut.category)
    )
    result_categories = await db.execute(stmt_categories)

    categories = [
        {"category": row.category, "total_amount": row.total_amount, "count": row.count}
        for row in result_categories
    ]

    return ok(
        f"Topups: {total_topups:,}, Cash outs closed: {total_cash_outs:,}, "
        f"Cash outs not closed: {total_cash_outs_unsettled:,} "
        f"({cash_outs_unsettled_count}), Transfers: {total_transfers:,} VND",
        {
            "total_topups": total_topups,
            "total_cash_outs": total_cash_outs,
            "total_cash_outs_unsettled": total_cash_outs_unsettled,
            "cash_outs_unsettled_count": cash_outs_unsettled_count,
            "total_transfers": total_transfers,
            "categories": categories,
        },
    )


def _sum_amounts_by_month(rows, amount_of) -> dict[date, int]:
    """Total the given amount of each row into its first-of-month bucket."""
    totals: dict[date, int] = defaultdict(int)
    for row in rows:
        if row.created_at:
            month_date = date(row.created_at.year, row.created_at.month, 1)
            totals[month_date] += amount_of(row)
    return totals


async def get_monthly_report(db: AsyncSession, tenant_id: str) -> dict:
    """Get monthly breakdown of transactions."""
    tenant_uuid = uuid.UUID(tenant_id)

    stmt_topups = select(Transfer).where(
        Transfer.tenant_id == tenant_uuid,
        Transfer.from_member_id.is_(None),
        Transfer.status == "completed",
    )
    result_topups = await db.execute(stmt_topups)
    topups = result_topups.scalars().all()

    topups_by_month = _sum_amounts_by_month(topups, lambda t: t.amount)

    stmt_cash_outs = select(CashOut).where(
        CashOut.tenant_id == tenant_uuid,
        CashOut.status == "closed",
    )
    result_cash_outs = await db.execute(stmt_cash_outs)
    cash_outs = result_cash_outs.scalars().all()

    cash_outs_by_month = _sum_amounts_by_month(cash_outs, lambda c: c.total_amount)

    # Unsettled expenses are real spending the month must show: reporting only
    # closed ones made a month with 1.4M open expenses report 0.
    stmt_unsettled = select(CashOut).where(
        CashOut.tenant_id == tenant_uuid,
        CashOut.status.notin_(("closed", "cancelled")),
    )
    result_unsettled = await db.execute(stmt_unsettled)
    unsettled = result_unsettled.scalars().all()

    unsettled_by_month = _sum_amounts_by_month(unsettled, lambda c: c.total_amount)

    # Completed member-to-member transfers only (matches the summary).
    stmt_transfers = select(Transfer).where(
        Transfer.tenant_id == tenant_uuid,
        Transfer.from_member_id.isnot(None),
        Transfer.status == "completed",
    )
    result_transfers = await db.execute(stmt_transfers)
    transfers = result_transfers.scalars().all()

    transfers_by_month = _sum_amounts_by_month(transfers, lambda t: t.amount)

    all_months = (
        set(topups_by_month.keys())
        | set(cash_outs_by_month.keys())
        | set(unsettled_by_month.keys())
        | set(transfers_by_month.keys())
    )

    months = [
        {
            "month": month.strftime("%B %Y"),
            "topups": topups_by_month.get(month, 0),
            "cash_outs": cash_outs_by_month.get(month, 0),
            "cash_outs_unsettled": unsettled_by_month.get(month, 0),
            "transfers": transfers_by_month.get(month, 0),
        }
        for month in sorted(all_months)
    ]

    return ok(
        f"Monthly report: {len(months)} month(s)" if months else "No monthly data found",
        {"months": months},
    )
