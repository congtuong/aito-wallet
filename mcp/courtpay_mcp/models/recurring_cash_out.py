"""RecurringCashOut model aligned with the backend schema."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from courtpay_mcp.models.base import Base, BaseMixin


class RecurringCashOut(Base, BaseMixin):
    __tablename__ = "recurring_cash_outs"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"))
    paid_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"))
    title: Mapped[str] = mapped_column(String)
    category: Mapped[str] = mapped_column(String)
    total_amount: Mapped[int] = mapped_column(Integer)
    discount_amount: Mapped[int] = mapped_column(Integer, default=0)
    line_items: Mapped[str] = mapped_column(Text)  # JSON array of line item templates
    cron_pattern: Mapped[str] = mapped_column(String)  # e.g. "weekly:tue", "monthly:1"
    next_run: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
