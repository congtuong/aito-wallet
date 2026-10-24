"""MCP tools for reporting."""
import uuid
from collections import defaultdict
from datetime import date
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from courtpay_mcp.models.cash_out import CashOut
from courtpay_mcp.models.transfer import Transfer
from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.tools._response import ok


def _split_balances_by_sign(
    balances: dict[uuid.UUID, int],
) -> tuple[list[tuple[uuid.UUID, int]], list[tuple[uuid.UUID, int]]]:
    """Split member balances into debtors (who owe) and creditors (who are owed)."""
    debtors = [(mid, -bal) for mid, bal in balances.items() if bal < 0]
    creditors = [(mid, bal) for mid, bal in balances.items() if bal > 0]
    return debtors, creditors


def _advance_debtor(
    debtors: list[tuple[uuid.UUID, int]],
    index: int,
    debtor_id: uuid.UUID,
    debtor_owes: int,
) -> int:
    """Move past a settled debtor, otherwise keep the remaining amount owed."""
    if debtor_owes == 0:
        return index + 1
    debtors[index] = (debtor_id, debtor_owes)
    return index


def _advance_creditor(
    creditors: list[tuple[uuid.UUID, int]],
    index: int,
    creditor_id: uuid.UUID,
    creditor_is_owed: int,
) -> int:
    """Move past a settled creditor, otherwise keep the remaining amount owed."""
    if creditor_is_owed == 0:
        return index + 1
    creditors[index] = (creditor_id, creditor_is_owed)
    return index


def _settle_debtors(
    debtors: list[tuple[uuid.UUID, int]],
    creditors: list[tuple[uuid.UUID, int]],
    member_names: dict[uuid.UUID, str],
) -> list[dict]:
    """Greedily match debtors against creditors to minimize transactions."""
    simplified = []
    i = j = 0

    while i < len(debtors) and j < len(creditors):
        debtor_id, debtor_owes = debtors[i]
        creditor_id, creditor_is_owed = creditors[j]

        amount = min(debtor_owes, creditor_is_owed)

        if amount > 0:
            simplified.append({
                "from_member_id": str(debtor_id),
                "to_member_id": str(creditor_id),
                "amount": amount,
                "from_name": member_names[debtor_id],
                "to_name": member_names[creditor_id],
            })

        debtor_owes -= amount
        creditor_is_owed -= amount

        i = _advance_debtor(debtors, i, debtor_id, debtor_owes)
        j = _advance_creditor(creditors, j, creditor_id, creditor_is_owed)

    return simplified


def simplify_debts(
    balances: dict[uuid.UUID, int],
    member_names: dict[uuid.UUID, str],
) -> list[dict]:
    """Simplify debt relationships to minimize transactions."""
    debtors, creditors = _split_balances_by_sign(balances)
    return _settle_debtors(debtors, creditors, member_names)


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

    stmt_transfers = select(func.sum(Transfer.amount)).where(
        Transfer.tenant_id == tenant_uuid,
    )
    result_transfers = await db.execute(stmt_transfers)
    total_transfers = result_transfers.scalar() or 0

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
        f"Topups: {total_topups:,}, Cash outs: {total_cash_outs:,}, Transfers: {total_transfers:,} VND",
        {
            "total_topups": total_topups,
            "total_cash_outs": total_cash_outs,
            "total_transfers": total_transfers,
            "categories": categories,
        },
    )


async def get_debts(db: AsyncSession, tenant_id: str) -> dict:
    """Get simplified debt report."""
    tenant_uuid = uuid.UUID(tenant_id)

    stmt_members = select(TenantMember).where(TenantMember.tenant_id == tenant_uuid)
    result_members = await db.execute(stmt_members)
    members = result_members.scalars().all()

    balances = {m.id: m.balance for m in members}
    member_names = {m.id: m.name for m in members}

    simplified = simplify_debts(balances, member_names)

    return ok(
        f"{len(simplified)} debt(s) to settle" if simplified else "No debts to settle",
        {"debts": simplified},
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

    stmt_transfers = select(Transfer).where(Transfer.tenant_id == tenant_uuid)
    result_transfers = await db.execute(stmt_transfers)
    transfers = result_transfers.scalars().all()

    transfers_by_month = _sum_amounts_by_month(transfers, lambda t: t.amount)

    all_months = (
        set(topups_by_month.keys())
        | set(cash_outs_by_month.keys())
        | set(transfers_by_month.keys())
    )

    months = [
        {
            "month": month.strftime("%B %Y"),
            "topups": topups_by_month.get(month, 0),
            "cash_outs": cash_outs_by_month.get(month, 0),
            "transfers": transfers_by_month.get(month, 0),
        }
        for month in sorted(all_months)
    ]

    return ok(
        f"Monthly report: {len(months)} month(s)" if months else "No monthly data found",
        {"months": months},
    )
