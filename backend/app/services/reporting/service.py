"""Reporting service for generating tenant reports.

This service provides summary, monthly breakdown, and debt reports
using repository protocol for data access.
"""

import uuid
from collections import defaultdict

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cash_out import CashOut
from app.models.transfer import Transfer
from app.models.tenant_member import TenantMember
from app.schemas.report import (
    ReportSummary,
    CategorySummary,
    DebtEntry,
    MonthlyBreakdown,
)
from app.services.reporting.debt import simplify_debts


class ReportingService:
    """Service for generating tenant reports."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def summary(self, tenant_id: uuid.UUID) -> ReportSummary:
        """Generate summary report with totals by category.

        Args:
            tenant_id: Tenant to generate report for

        Returns:
            Summary report with total amounts and category breakdown
        """
        # Get total payments (topups via Transfer with from_member_id IS NULL)
        stmt_payments = select(func.sum(Transfer.amount)).where(
            Transfer.tenant_id == tenant_id,
            Transfer.from_member_id.is_(None),
            Transfer.status == "completed",
        )
        result_payments = await self.db.execute(stmt_payments)
        total_payments = result_payments.scalar() or 0

        # Get total cash outs
        stmt_cash_outs = select(func.sum(CashOut.total_amount)).where(
            CashOut.tenant_id == tenant_id,
            CashOut.status == "closed",
        )
        result_cash_outs = await self.db.execute(stmt_cash_outs)
        total_cash_outs = result_cash_outs.scalar() or 0

        # Get total transfers (member-to-member only, from_member_id IS NOT NULL)
        stmt_transfers = select(func.sum(Transfer.amount)).where(
            Transfer.tenant_id == tenant_id,
            Transfer.from_member_id.is_not(None),
            Transfer.status == "completed",
        )
        result_transfers = await self.db.execute(stmt_transfers)
        total_transfers = result_transfers.scalar() or 0

        # Get category breakdown
        stmt_categories = (
            select(
                CashOut.category,
                func.sum(CashOut.total_amount).label("total_amount"),
                func.count(CashOut.id).label("count"),
            )
            .where(CashOut.tenant_id == tenant_id, CashOut.status == "closed")
            .group_by(CashOut.category)
        )
        result_categories = await self.db.execute(stmt_categories)

        by_category: list[CategorySummary] = []
        for row in result_categories:
            by_category.append(
                CategorySummary(
                    category=row.category,
                    total_amount=row.total_amount,
                    count=row.count,
                )
            )

        return ReportSummary(
            total_payments=total_payments,
            total_cash_outs=total_cash_outs,
            total_transfers=total_transfers,
            by_category=by_category,
        )

    async def monthly_breakdown(self, tenant_id: uuid.UUID) -> list[MonthlyBreakdown]:
        """Generate monthly breakdown of transactions.

        Args:
            tenant_id: Tenant to generate report for

        Returns:
            List of monthly breakdowns sorted by month
        """
        from datetime import date

        # Get all payments (topups) and group by month in Python
        stmt_payments = select(Transfer).where(
            Transfer.tenant_id == tenant_id,
            Transfer.from_member_id.is_(None),
            Transfer.status == "completed",
        )
        result_payments = await self.db.execute(stmt_payments)
        payments = result_payments.scalars().all()

        payments_by_month: dict[date, int] = defaultdict(int)
        for payment in payments:
            if payment.created_at:
                month_date = date(payment.created_at.year, payment.created_at.month, 1)
                payments_by_month[month_date] += payment.amount

        # Get all cash outs and group by month
        stmt_cash_outs = select(CashOut).where(
            CashOut.tenant_id == tenant_id,
            CashOut.status == "closed",
        )
        result_cash_outs = await self.db.execute(stmt_cash_outs)
        cash_outs = result_cash_outs.scalars().all()

        cash_outs_by_month: dict[date, int] = defaultdict(int)
        for cash_out in cash_outs:
            if cash_out.created_at:
                month_date = date(
                    cash_out.created_at.year, cash_out.created_at.month, 1
                )
                cash_outs_by_month[month_date] += cash_out.total_amount

        # Get all transfers (member-to-member only) and group by month
        stmt_transfers = select(Transfer).where(
            Transfer.tenant_id == tenant_id,
            Transfer.from_member_id.is_not(None),
            Transfer.status == "completed",
        )
        result_transfers = await self.db.execute(stmt_transfers)
        transfers = result_transfers.scalars().all()

        transfers_by_month: dict[date, int] = defaultdict(int)
        for transfer in transfers:
            if transfer.created_at:
                month_date = date(
                    transfer.created_at.year, transfer.created_at.month, 1
                )
                transfers_by_month[month_date] += transfer.amount

        # Combine all months
        all_months = (
            set(payments_by_month.keys())
            | set(cash_outs_by_month.keys())
            | set(transfers_by_month.keys())
        )

        breakdowns: list[MonthlyBreakdown] = []
        for month in sorted(all_months):
            breakdowns.append(
                MonthlyBreakdown(
                    month=month,
                    total_payments=int(payments_by_month.get(month, 0)),
                    total_cash_outs=int(cash_outs_by_month.get(month, 0)),
                    total_transfers=int(transfers_by_month.get(month, 0)),
                )
            )

        return breakdowns

    async def debts(
        self, tenant_id: uuid.UUID, page: int = 1, page_size: int = 20
    ) -> tuple[list[DebtEntry], int]:
        """Generate debt report showing who owes whom with simplification.

        Args:
            tenant_id: Tenant to generate report for
            page: Page number
            page_size: Items per page

        Returns:
            Tuple of (paginated list of debt entries, total count)
        """
        # Get all members with their balances
        stmt_members = select(TenantMember).where(TenantMember.tenant_id == tenant_id)
        result_members = await self.db.execute(stmt_members)
        members = result_members.scalars().all()

        # Create a mapping of member_id to member
        member_map: dict[uuid.UUID, TenantMember] = {m.id: m for m in members}

        # Build debt list based on balances
        # Members with negative balances owe money
        # Members with positive balances are owed money
        debts: list[dict] = []

        for member in members:
            if member.balance < 0:
                # Member owes money - create debt entries
                # We'll simplify this later
                debts.append(
                    {
                        "from_member_id": member.id,
                        "to_member_id": None,  # Will be determined by simplification
                        "amount": -member.balance,
                    }
                )

        # For now, create a simplified version where
        # we match negative balances to positive balances
        debtors: list[tuple[uuid.UUID, int]] = [
            (m.id, -m.balance) for m in members if m.balance < 0
        ]
        creditors: list[tuple[uuid.UUID, int]] = [
            (m.id, m.balance) for m in members if m.balance > 0
        ]

        # Match debtors to creditors
        raw_debts: list[dict] = []
        i = j = 0

        while i < len(debtors) and j < len(creditors):
            debtor_id, debtor_owes = debtors[i]
            creditor_id, creditor_is_owed = creditors[j]

            amount = min(debtor_owes, creditor_is_owed)

            if amount > 0:
                raw_debts.append(
                    {
                        "from_member_id": debtor_id,
                        "to_member_id": creditor_id,
                        "amount": amount,
                    }
                )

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

        # Simplify debts
        simplified = simplify_debts(raw_debts)

        # Convert to DebtEntry with member names
        result: list[DebtEntry] = []
        for debt in simplified:
            from_member = member_map.get(debt["from_member_id"])
            to_member = member_map.get(debt["to_member_id"])

            if from_member and to_member:
                result.append(
                    DebtEntry(
                        from_member_id=str(debt["from_member_id"]),
                        from_name=from_member.name,
                        to_member_id=str(debt["to_member_id"]),
                        to_name=to_member.name,
                        amount=debt["amount"],
                    )
                )

        total_count = len(result)
        paginated_result = result[(page - 1) * page_size : page * page_size]
        return paginated_result, total_count
