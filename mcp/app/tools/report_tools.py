"""MCP tools for reporting."""
import uuid
from collections import defaultdict
from datetime import date
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.cash_out import CashOut
from app.models.transfer import Transfer
from app.models.tenant_member import TenantMember
from app.tools._response import ok


def simplify_debts(
    balances: dict[uuid.UUID, int],
    member_names: dict[uuid.UUID, str],
) -> list[dict]:
    """Simplify debt relationships to minimize transactions."""
    debtors = [(mid, -bal) for mid, bal in balances.items() if bal < 0]
    creditors = [(mid, bal) for mid, bal in balances.items() if bal > 0]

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

        if debtor_owes == 0:
            i += 1
        else:
            debtors[i] = (debtor_id, debtor_owes)

        if creditor_is_owed == 0:
            j += 1
        else:
            creditors[j] = (creditor_id, creditor_is_owed)

    return simplified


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

    topups_by_month: dict[date, int] = defaultdict(int)
    for topup in topups:
        if topup.created_at:
            month_date = date(topup.created_at.year, topup.created_at.month, 1)
            topups_by_month[month_date] += topup.amount

    stmt_cash_outs = select(CashOut).where(
        CashOut.tenant_id == tenant_uuid,
        CashOut.status == "closed",
    )
    result_cash_outs = await db.execute(stmt_cash_outs)
    cash_outs = result_cash_outs.scalars().all()

    cash_outs_by_month: dict[date, int] = defaultdict(int)
    for cash_out in cash_outs:
        if cash_out.created_at:
            month_date = date(cash_out.created_at.year, cash_out.created_at.month, 1)
            cash_outs_by_month[month_date] += cash_out.total_amount

    stmt_transfers = select(Transfer).where(Transfer.tenant_id == tenant_uuid)
    result_transfers = await db.execute(stmt_transfers)
    transfers = result_transfers.scalars().all()

    transfers_by_month: dict[date, int] = defaultdict(int)
    for transfer in transfers:
        if transfer.created_at:
            month_date = date(transfer.created_at.year, transfer.created_at.month, 1)
            transfers_by_month[month_date] += transfer.amount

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
