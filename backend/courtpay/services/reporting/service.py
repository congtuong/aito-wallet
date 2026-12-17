"""Reporting service for generating tenant reports.

This service provides summary, monthly breakdown, and debt reports
using repository protocol for data access.
"""

import uuid
from datetime import datetime

from sqlalchemy import select, func, literal_column
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.cash_out import CashOut
from courtpay.models.transfer import Transfer
from courtpay.models.tenant_member import TenantMember
from courtpay.schemas.report import (
    ReportSummary,
    CategorySummary,
    DebtEntry,
    MonthlyBreakdown,
)
from courtpay.services.reporting.debt import simplify_debts


# PostgreSQL resolves two parameter placeholders as different expressions, so
# `date_trunc($1, created_at)` in SELECT and `date_trunc($2, created_at)` in
# GROUP BY fails with "column must appear in the GROUP BY clause". Inline the
# unit so both clauses use the same literal expression.
_MONTH_UNIT = literal_column("'month'")


def monthly_total_statement(model, amount_column, *criteria):
    """One row per month with the summed *amount_column*."""
    month = func.date_trunc(_MONTH_UNIT, model.created_at)
    return (
        select(month.label("month"), func.sum(amount_column).label("total_amount"))
        .where(*criteria)
        .group_by(month)
    )


def to_date(val):
    """Normalize a month bucket value to a ``date``."""
    if hasattr(val, "date"):
        return val.date()
    if isinstance(val, str):
        return datetime.fromisoformat(val.replace(" ", "T")).date()
    return val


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

        # Pending approvals are visible but never counted as spend until they
        # close (closing is what creates the settlement transfers).
        stmt_pending = select(
            func.count(CashOut.id), func.coalesce(func.sum(CashOut.total_amount), 0)
        ).where(
            CashOut.tenant_id == tenant_id,
            CashOut.status == "pending_approval",
        )
        pending_result = await self.db.execute(stmt_pending)
        pending_count, pending_amount = pending_result.one()

        stmt_unsettled = select(
            func.count(CashOut.id), func.coalesce(func.sum(CashOut.total_amount), 0)
        ).where(
            CashOut.tenant_id == tenant_id,
            CashOut.status.not_in(["closed", "cancelled"]),
        )
        unsettled_result = await self.db.execute(stmt_unsettled)
        unsettled_count, unsettled_amount = unsettled_result.one()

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
            pending_cash_outs_count=int(pending_count or 0),
            pending_cash_outs_amount=int(pending_amount or 0),
            cash_outs_unsettled_count=int(unsettled_count or 0),
            cash_outs_unsettled_amount=int(unsettled_amount or 0),
            by_category=by_category,
        )

    async def monthly_breakdown(self, tenant_id: uuid.UUID) -> list[MonthlyBreakdown]:
        """Generate monthly breakdown of transactions using database aggregation.

        Args:
            tenant_id: Tenant to generate report for

        Returns:
            List of monthly breakdowns sorted by month
        """
        payments_by_month = await self._monthly_payments(tenant_id)
        cash_outs_by_month = await self._monthly_cash_outs(tenant_id)
        unsettled_by_month = await self._monthly_unsettled_cash_outs(tenant_id)
        transfers_by_month = await self._monthly_transfers(tenant_id)

        # Combine all months
        all_months = (
            set(payments_by_month.keys())
            | set(cash_outs_by_month.keys())
            | set(unsettled_by_month.keys())
            | set(transfers_by_month.keys())
        )

        breakdowns: list[MonthlyBreakdown] = []
        for month in sorted(all_months):
            breakdowns.append(
                MonthlyBreakdown(
                    month=month,
                    total_payments=int(payments_by_month.get(month, 0)),
                    total_cash_outs=int(cash_outs_by_month.get(month, 0)),
                    total_cash_outs_unsettled=int(unsettled_by_month.get(month, 0)),
                    total_transfers=int(transfers_by_month.get(month, 0)),
                )
            )

        return breakdowns

    async def _monthly_payments(self, tenant_id: uuid.UUID) -> dict:
        """Monthly totals of topup payments."""
        stmt_payments = monthly_total_statement(
            Transfer,
            Transfer.amount,
            Transfer.tenant_id == tenant_id,
            Transfer.from_member_id.is_(None),
            Transfer.status == "completed",
        )
        result_payments = await self.db.execute(stmt_payments)
        return {to_date(row.month): row.total_amount for row in result_payments}

    async def _monthly_cash_outs(self, tenant_id: uuid.UUID) -> dict:
        """Monthly totals of closed cash outs."""
        stmt_cash_outs = monthly_total_statement(
            CashOut,
            CashOut.total_amount,
            CashOut.tenant_id == tenant_id,
            CashOut.status == "closed",
        )
        result_cash_outs = await self.db.execute(stmt_cash_outs)
        return {to_date(row.month): row.total_amount for row in result_cash_outs}

    async def _monthly_unsettled_cash_outs(self, tenant_id: uuid.UUID) -> dict:
        """Monthly totals of unsettled cash outs."""
        stmt_cash_outs = monthly_total_statement(
            CashOut,
            CashOut.total_amount,
            CashOut.tenant_id == tenant_id,
            CashOut.status.not_in(["closed", "cancelled"]),
        )
        result_cash_outs = await self.db.execute(stmt_cash_outs)
        return {to_date(row.month): row.total_amount for row in result_cash_outs}

    async def _monthly_transfers(self, tenant_id: uuid.UUID) -> dict:
        """Monthly totals of member-to-member transfers."""
        stmt_transfers = monthly_total_statement(
            Transfer,
            Transfer.amount,
            Transfer.tenant_id == tenant_id,
            Transfer.from_member_id.is_not(None),
            Transfer.status == "completed",
        )
        result_transfers = await self.db.execute(stmt_transfers)
        return {to_date(row.month): row.total_amount for row in result_transfers}

    async def debts(
        self, tenant_id: uuid.UUID, page: int = 1, page_size: int = 20
    ) -> tuple[list[DebtEntry], int]:
        """Generate debt report showing who owes whom with simplification.

        Uses only pending/progressing transfers (not member balances) so the
        report reflects actual outstanding debts.

        Args:
            tenant_id: Tenant to generate report for
            page: Page number
            page_size: Items per page

        Returns:
            Tuple of (paginated list of debt entries, total count)
        """
        # Fetch pending/progressing/partially-paid transfers (exclude topups)
        stmt_transfers = select(Transfer).where(
            Transfer.tenant_id == tenant_id,
            Transfer.from_member_id.is_not(None),
            Transfer.status.in_(["pending", "progressing", "partially_paid"]),
        )
        result_transfers = await self.db.execute(stmt_transfers)
        transfers = result_transfers.scalars().all()

        # Build raw debt list from actual remaining amounts
        raw_debts = _build_raw_debts(transfers)

        # Simplify debts
        simplified = simplify_debts(raw_debts)

        # Fetch member names for result
        member_map = await self._load_member_map(simplified)

        # Convert to DebtEntry with member names
        result = _build_debt_entries(simplified, member_map)

        total_count = len(result)
        paginated_result = result[(page - 1) * page_size : page * page_size]
        return paginated_result, total_count

    async def _load_member_map(self, simplified: list[dict]) -> dict:
        """Fetch the member rows referenced by the simplified debts."""
        member_ids = {d["from_member_id"] for d in simplified} | {
            d["to_member_id"] for d in simplified
        }
        member_map: dict[uuid.UUID, TenantMember] = {}
        if member_ids:
            stmt_members = select(TenantMember).where(
                TenantMember.id.in_(list(member_ids))
            )
            result_members = await self.db.execute(stmt_members)
            member_map = {m.id: m for m in result_members.scalars().all()}
        return member_map


def _build_raw_debts(transfers) -> list[dict]:
    """Raw debt entries built from actual remaining amounts."""
    raw_debts: list[dict] = []
    for t in transfers:
        raw_debts.append(
            {
                "from_member_id": t.from_member_id,
                "to_member_id": t.to_member_id,
                "amount": t.remaining_amount,
            }
        )
    return raw_debts


def _build_debt_entries(simplified: list[dict], member_map: dict) -> list[DebtEntry]:
    """Convert simplified debts into ``DebtEntry`` rows with member names."""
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
    return result
