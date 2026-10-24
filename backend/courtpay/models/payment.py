import uuid

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from courtpay.models.base import Base, BaseMixin


class PaymentWebhook(Base, BaseMixin):
    __tablename__ = "payment_webhooks"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id"), nullable=True, index=True
    )
    provider: Mapped[str] = mapped_column(String, index=True)
    parser_type: Mapped[str] = mapped_column(String)
    provider_transaction_id: Mapped[str | None] = mapped_column(
        String, nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String, default="received")
    matched_transfer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("transfers.id"),
        nullable=True,
        index=True,
    )
    parsed_payload: Mapped[dict] = mapped_column(JSONB)
    raw_payload: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
