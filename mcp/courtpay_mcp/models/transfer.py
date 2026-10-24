"""Transfer model."""
import uuid
from datetime import datetime
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from courtpay_mcp.models.base import Base, BaseMixin


class Transfer(Base, BaseMixin):
    """Represents a money transfer between members or external topup."""
    __tablename__ = "transfers"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    cash_out_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cash_outs.id"), nullable=True, index=True)
    from_member_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tenant_members.id"), nullable=True)
    to_member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"))
    amount: Mapped[int] = mapped_column(Integer)
    paid_amount: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"))
    status: Mapped[str] = mapped_column(String, default="completed", index=True)
    settlement_method: Mapped[str] = mapped_column(String, default="manual")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    settled_by_webhook_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    source: Mapped[str] = mapped_column(String, default="manual")
    verified_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tenant_members.id"), nullable=True)
    split_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cash_out_line_splits.id", ondelete="SET NULL"), nullable=True, index=True)
