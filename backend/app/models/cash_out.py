import uuid

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, BaseMixin


class CashOut(Base, BaseMixin):
    __tablename__ = "cash_outs"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"))
    paid_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"))
    title: Mapped[str] = mapped_column(String)
    category: Mapped[str] = mapped_column(String)  # booking, ministop, coaching, equipment, other
    total_amount: Mapped[int] = mapped_column(Integer)
    split_type: Mapped[str] = mapped_column(String, default="equal")  # equal, custom, percentage
    status: Mapped[str] = mapped_column(String, default="open")  # open, closed, cancelled
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CashOutParticipant(Base):
    __tablename__ = "cash_out_participants"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    cash_out_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cash_outs.id"), index=True)
    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"), index=True)
    share_amount: Mapped[int] = mapped_column(Integer)
