"""Tenant ↔ Telegram group linkage model.

Multi-group per tenant (composite UNIQUE on tenant_id + telegram_chat_id).
Same chat cannot be linked twice to the same tenant, but the same chat
_can_ appear against multiple tenants at the DB level — the application
enforces one-tenant-per-chat for clarity.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, BaseMixin


class TenantTelegramGroup(Base, BaseMixin):
    __tablename__ = "tenant_telegram_groups"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    telegram_chat_id: Mapped[str] = mapped_column(
        String(64), index=True, nullable=False
    )
    telegram_chat_title: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    linked_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    linked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "telegram_chat_id",
            name="uq_tenant_telegram_group_tenant_chat",
        ),
    )


class TenantGroupLinkToken(Base, BaseMixin):
    __tablename__ = "tenant_group_link_tokens"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    token: Mapped[str] = mapped_column(
        String(128), unique=True, nullable=False
    )
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
