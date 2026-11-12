import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime

from courtpay.models.base import Base, BaseMixin


class RecurringCashOut(Base, BaseMixin):
    __tablename__ = "recurring_cash_outs"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), nullable=True
    )
    paid_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), nullable=True
    )
    title: Mapped[str] = mapped_column(String)
    category: Mapped[str] = mapped_column(
        String
    )  # booking, ministop, coaching, equipment, other
    total_amount: Mapped[int] = mapped_column(Integer)
    discount_amount: Mapped[int] = mapped_column(Integer, default=0)
    line_items: Mapped[str] = mapped_column(Text)  # JSON array of line item templates
    cron_pattern: Mapped[str] = mapped_column(String)  # e.g. "weekly:tue", "monthly:1"
    # Timezone-aware: the schedule is computed from ``now_utc()`` and the
    # worker compares it to an aware "now". A naive column made every insert
    # (and the due scan) raise on PostgreSQL.
    next_run: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
