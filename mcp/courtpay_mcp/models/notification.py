"""Notification model aligned with the backend schema."""

import uuid

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy import JSON
from sqlalchemy.orm import Mapped, mapped_column

from courtpay_mcp.models.base import Base, BaseMixin


class Notification(Base, BaseMixin):
    __tablename__ = "notifications"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    member_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenant_members.id"), index=True
    )
    type: Mapped[str] = mapped_column(String)
    title: Mapped[str] = mapped_column(String)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    notif_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    # Outbox per-channel state, same shape the backend worker drains. MCP
    # producers can only reach in-app (they have no user-preference or
    # transport checks), so that is the only entry they write.
    delivery_status: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
