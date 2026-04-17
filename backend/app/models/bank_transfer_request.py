import uuid

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, BaseMixin


class BankTransferRequest(Base, BaseMixin):
    __tablename__ = "bank_transfer_requests"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    payer_member_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenant_members.id"),
        index=True,
    )
    receiver_member_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenant_members.id"),
        index=True,
    )
    amount: Mapped[int] = mapped_column(Integer)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    transfer_content: Mapped[str] = mapped_column(String, unique=True, index=True)
    status: Mapped[str] = mapped_column(String, default="pending")
