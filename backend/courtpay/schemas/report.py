from datetime import date
from pydantic import BaseModel


class CategorySummary(BaseModel):
    category: str
    total_amount: int
    count: int


class ReportSummary(BaseModel):
    total_payments: int
    total_cash_outs: int
    total_transfers: int
    # Approval-gate visibility: pending rows are not counted as spend, but
    # the dashboard/stats surface needs to show that they exist.
    pending_cash_outs_count: int = 0
    pending_cash_outs_amount: int = 0
    # Every non-closed, non-cancelled expense (matches the assistant's
    # unsettled-expense report).
    cash_outs_unsettled_count: int = 0
    cash_outs_unsettled_amount: int = 0
    by_category: list[CategorySummary]


class DebtEntry(BaseModel):
    from_member_id: str
    from_name: str
    to_member_id: str
    to_name: str
    amount: int


class MonthlyBreakdown(BaseModel):
    month: date
    total_payments: int
    total_cash_outs: int
    total_cash_outs_unsettled: int = 0
    total_transfers: int


class ExportResponse(BaseModel):
    data: str
    format: str
    content_type: str
