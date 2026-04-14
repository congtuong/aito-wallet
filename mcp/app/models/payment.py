"""Payment model."""
import uuid
from sqlalchemy import ForeignKey, Integer, String, Text, Text as JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base, BaseMixin


class Payment(Base, BaseMixin):
    """Represents a payment from a member."""
    __tablename__ = "payments"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"), index=True)
    amount: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="pending")
    verified_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tenant_members.id"), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    transaction_id: Mapped[str | None] = mapped_column(String, nullable=True)
    provider: Mapped[str | None] = mapped_column(String, nullable=True)
    raw_payload: Mapped[dict | None] = mapped_column(Text, nullable=True)
