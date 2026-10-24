"""Tenant ↔ Telegram group linkage model (agents service mirror).

The agents service queries these tables directly from the shared Postgres
instance. The schema is owned by the backend (alembic), but we mirror the
model here so the bot's group_link handler can resolve mappings without a
service-to-service HTTP round-trip.

Note: FK constraints to `tenants.id` and `users.id` are declared on the
backend-side model (alembic migration) but omitted here — the agents
service does not own those tables and would fail to bootstrap a fresh
SQLite test schema with cross-schema FK references.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from courtpay_agents.models.base import Base, BaseMixin


class TenantTelegramGroup(Base, BaseMixin):
    __tablename__ = "tenant_telegram_groups"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(), index=True, nullable=False
    )
    telegram_chat_id: Mapped[str] = mapped_column(
        String(64), index=True, nullable=False
    )
    telegram_chat_title: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    linked_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(), nullable=True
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
        Uuid(), index=True, nullable=False
    )
    token: Mapped[str] = mapped_column(
        String(128), unique=True, nullable=False
    )
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
