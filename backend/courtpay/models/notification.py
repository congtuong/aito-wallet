import uuid

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from courtpay.models.base import Base, BaseMixin


class Notification(Base, BaseMixin):
    __tablename__ = "notifications"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    member_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), index=True, nullable=True
    )
    type: Mapped[str] = mapped_column(String)
    title: Mapped[str] = mapped_column(String)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    notif_metadata: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    # Outbox: per-channel delivery state. Shape:
    # {"<channel>": {"status": "pending|sending|sent|failed|dead_letter",
    #                "attempts": int, "next_retry_at": iso|None,
    #                "claim_id": hex|None, "lease_expires_at": iso|None,
    #                "delivered_at": iso|None, "last_error": str|None}}
    delivery_status: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    # Denormalized flag kept in sync with delivery_status by a trigger so
    # the partial index ix_notifications_pending_any can use a simple
    # predicate (Postgres rejects subqueries in index predicates).
    has_pending: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
