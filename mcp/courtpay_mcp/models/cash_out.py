"""CashOut models aligned with the backend schema."""

import uuid

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from courtpay_mcp.models.base import Base, BaseMixin


class CashOut(Base, BaseMixin):
    """Represents a shared expense (cash out)."""
    __tablename__ = "cash_outs"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"))
    paid_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"))
    title: Mapped[str] = mapped_column(String)
    category: Mapped[str] = mapped_column(String)
    total_amount: Mapped[int] = mapped_column(Integer)
    discount_amount: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String, default="open")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CashOutLineItem(Base, BaseMixin):
    """Line item for a cash out (invoice-style)."""
    __tablename__ = "cash_out_line_items"

    cash_out_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cash_outs.id", ondelete="CASCADE"))
    description: Mapped[str] = mapped_column(String(500))
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    unit_price: Mapped[int] = mapped_column(Integer)
    discount_amount: Mapped[int] = mapped_column(Integer, default=0)
    amount: Mapped[int] = mapped_column(Integer)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class CashOutLineSplit(Base, BaseMixin):
    """Member share allocation for a specific line item."""
    __tablename__ = "cash_out_line_splits"

    cash_out_line_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cash_out_line_items.id", ondelete="CASCADE"),
        index=True,
    )
    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"), index=True)
    share_amount: Mapped[int] = mapped_column(Integer)
