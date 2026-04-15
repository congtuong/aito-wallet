import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, BaseMixin


class RecurringCashOut(Base, BaseMixin):
    __tablename__ = "recurring_cash_outs"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"))
    paid_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"))
    title: Mapped[str] = mapped_column(String)
    category: Mapped[str] = mapped_column(
        String
    )  # booking, ministop, coaching, equipment, other
    total_amount: Mapped[int] = mapped_column(Integer)
    split_type: Mapped[str] = mapped_column(
        String, default="equal"
    )  # equal, custom, percentage
    participant_ids: Mapped[str] = mapped_column(Text)  # JSON array of member IDs
    custom_splits: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )  # JSON object for custom/percentage
    cron_pattern: Mapped[str] = mapped_column(String)  # e.g. "weekly:tue", "monthly:1"
    next_run: Mapped[str | None] = mapped_column(nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
