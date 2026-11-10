import uuid

from sqlalchemy import ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from courtpay.models.base import Base, BaseMixin


class PaymentWebhook(Base, BaseMixin):
    __tablename__ = "payment_webhooks"
    __table_args__ = (
        # A provider's transaction id is unique per merchant account, not
        # globally: two merchants can both have transaction 92704. Deliveries
        # are replayed, so this index is what stops double-crediting.
        Index(
            "uq_payment_webhooks_user_provider_txn",
            "user_id",
            "provider",
            "provider_transaction_id",
            unique=True,
            postgresql_where=text("provider_transaction_id IS NOT NULL"),
        ),
    )

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )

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
