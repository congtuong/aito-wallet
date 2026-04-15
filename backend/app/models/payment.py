import uuid

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, BaseMixin


class Payment(Base, BaseMixin):
    __tablename__ = "payments"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    member_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenant_members.id"), index=True
    )
    amount: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(
        String
    )  # sepay, vnpay, momo, cash, bank_transfer, manual
    status: Mapped[str] = mapped_column(
        String, default="pending"
    )  # pending, verified, rejected
    verified_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), nullable=True
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    transaction_id: Mapped[str | None] = mapped_column(String, nullable=True)
    provider: Mapped[str | None] = mapped_column(String, nullable=True)
    raw_payload: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
