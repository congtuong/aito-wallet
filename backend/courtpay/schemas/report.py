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
    total_transfers: int


class ExportResponse(BaseModel):
    data: str
    format: str
    content_type: str
