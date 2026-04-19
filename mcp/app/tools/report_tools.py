"""MCP tools for reporting."""
import uuid
from collections import defaultdict
from datetime import date, datetime
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.cash_out import CashOut
from app.models.transfer import Transfer
from app.models.tenant_member import TenantMember


def simplify_debts(
    balances: dict[uuid.UUID, int],
    member_names: dict[uuid.UUID, str],
) -> list[dict]:
    """Simplify debt relationships to minimize transactions.

    Args:
        balances: Dict of member_id -> balance (negative = owes, positive = owed)
        member_names: Dict of member_id -> name

    Returns:
        List of simplified debt entries
    """
    # Separate debtors and creditors
    debtors = [(mid, -bal) for mid, bal in balances.items() if bal < 0]
    creditors = [(mid, bal) for mid, bal in balances.items() if bal > 0]

    # Match debtors to creditors
    simplified = []
    i = j = 0

    while i < len(debtors) and j < len(creditors):
        debtor_id, debtor_owes = debtors[i]
        creditor_id, creditor_is_owed = creditors[j]

        amount = min(debtor_owes, creditor_is_owed)

        if amount > 0:
            simplified.append({
                "from_member_id": debtor_id,
                "to_member_id": creditor_id,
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


async def get_summary(db: AsyncSession, tenant_id: str) -> str:
    """Get summary report with totals by category.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string

    Returns:
        Formatted summary report
    """
    tenant_uuid = uuid.UUID(tenant_id)

    # Total topups (from_member_id IS NULL, status = completed)
    stmt_topups = select(func.sum(Transfer.amount)).where(
        Transfer.tenant_id == tenant_uuid,
        Transfer.from_member_id.is_(None),
        Transfer.status == "completed",
    )
    result_topups = await db.execute(stmt_topups)
    total_topups = result_topups.scalar() or 0

    # Total closed cash outs
    stmt_cash_outs = select(func.sum(CashOut.total_amount)).where(
        CashOut.tenant_id == tenant_uuid,
        CashOut.status == "closed",
    )
    result_cash_outs = await db.execute(stmt_cash_outs)
    total_cash_outs = result_cash_outs.scalar() or 0

    # Total transfers
    stmt_transfers = select(func.sum(Transfer.amount)).where(
        Transfer.tenant_id == tenant_uuid,
    )
    result_transfers = await db.execute(stmt_transfers)
    total_transfers = result_transfers.scalar() or 0

    # Category breakdown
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

    lines = [
        "Summary Report",
        "=" * 40,
        f"Total Topups: {total_topups:,} VND",
        f"Total Cash Outs: {total_cash_outs:,} VND",
        f"Total Transfers: {total_transfers:,} VND",
        "",
        "By Category:",
    ]

    for row in result_categories:
        lines.append(f"  {row.category}: {row.total_amount:,} VND ({row.count} transactions)")

    return "\n".join(lines)


async def get_debts(db: AsyncSession, tenant_id: str) -> str:
    """Get simplified debt report.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string

    Returns:
        Formatted debt report
    """
    tenant_uuid = uuid.UUID(tenant_id)

    # Get all members with balances
    stmt_members = select(TenantMember).where(TenantMember.tenant_id == tenant_uuid)
    result_members = await db.execute(stmt_members)
    members = result_members.scalars().all()

    if not members:
        return "No members found."

    # Build balances dict and member names
    balances = {m.id: m.balance for m in members}
    member_names = {m.id: m.name for m in members}

    # Simplify debts
    simplified = simplify_debts(balances, member_names)

    if not simplified:
        return "No debts to settle."

    lines = ["Debts (simplified):", ""]
    for debt in simplified:
        lines.append(
            f"{debt['from_name']} owes {debt['to_name']}: {debt['amount']:,} VND"
        )

    return "\n".join(lines)


async def get_monthly_report(db: AsyncSession, tenant_id: str) -> str:
    """Get monthly breakdown of transactions.

    Args:
        db: Database session
        tenant_id: Tenant UUID as string

    Returns:
        Formatted monthly report
    """
    tenant_uuid = uuid.UUID(tenant_id)

    # Get all topups (from_member_id IS NULL, status = completed)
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

    # Get all cash outs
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

    # Get all transfers
    stmt_transfers = select(Transfer).where(Transfer.tenant_id == tenant_uuid)
    result_transfers = await db.execute(stmt_transfers)
    transfers = result_transfers.scalars().all()

    transfers_by_month: dict[date, int] = defaultdict(int)
    for transfer in transfers:
        if transfer.created_at:
            month_date = date(transfer.created_at.year, transfer.created_at.month, 1)
            transfers_by_month[month_date] += transfer.amount

    # Combine all months
    all_months = (
        set(topups_by_month.keys())
        | set(cash_outs_by_month.keys())
        | set(transfers_by_month.keys())
    )

    if not all_months:
        return "No monthly data found."

    lines = ["Monthly Breakdown:", ""]
    for month in sorted(all_months):
        month_str = month.strftime("%B %Y")
        lines.append(f"{month_str}:")
        lines.append(f"  Topups: {topups_by_month.get(month, 0):,} VND")
        lines.append(f"  Cash Outs: {cash_outs_by_month.get(month, 0):,} VND")
        lines.append(f"  Transfers: {transfers_by_month.get(month, 0):,} VND")
        lines.append("")

    return "\n".join(lines)
