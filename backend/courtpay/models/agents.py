"""Agent models consolidated for database migrations."""

import uuid
from typing import Optional
from sqlalchemy import Text, DateTime, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from courtpay.models.base import Base, BaseMixin


class UserApiKey(Base, BaseMixin):
    """User-provided API key for a specific LLM provider."""

    __tablename__ = "user_api_keys"
    user_id: Mapped[uuid.UUID] = mapped_column(index=True)
    provider: Mapped[str] = mapped_column(index=True)
    model: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    config: Mapped[dict] = mapped_column(JSONB, default=dict, nullable=False)
    encrypted_credentials: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True
    )
    # Legacy single-key column; new writes use encrypted_credentials.
    encrypted_key: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class AgentSession(Base, BaseMixin):
    """Agent session for storing conversation history."""

    __tablename__ = "agent_sessions"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "channel",
            "external_session_key",
            name="uq_agent_sessions_external_session_scope",
        ),
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(index=True)
    member_id: Mapped[uuid.UUID] = mapped_column(index=True)
    name: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    channel: Mapped[str] = mapped_column(default="web")  # "web" or "telegram"
    external_session_key: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True, index=True
    )
    _messages: Mapped[str] = mapped_column(Text, name="messages", default="")
    updated_at: Mapped[str] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class TelegramLink(Base, BaseMixin):
    """Link between a user and their Telegram account."""

    __tablename__ = "telegram_links"
    user_id: Mapped[uuid.UUID] = mapped_column(index=True)
    telegram_chat_id: Mapped[str] = mapped_column(index=True)
    telegram_user_id: Mapped[str] = mapped_column(index=True)
    active_tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        nullable=True, index=True
    )
    active_session_id: Mapped[uuid.UUID | None] = mapped_column(
        nullable=True, index=True
    )


class TelegramLinkToken(Base, BaseMixin):
    """Temporary token for linking a Telegram account."""

    __tablename__ = "telegram_link_tokens"
    token: Mapped[str] = mapped_column(index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(index=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(index=True)
    expires_at: Mapped[DateTime] = mapped_column(DateTime)
    used_at: Mapped[DateTime | None] = mapped_column(DateTime, nullable=True)
