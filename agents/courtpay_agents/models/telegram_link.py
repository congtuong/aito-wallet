"""Telegram link model."""

import uuid

from sqlalchemy.orm import Mapped, mapped_column

from courtpay_agents.models.base import Base, BaseMixin


class TelegramLink(Base, BaseMixin):
    """Link between a user and their Telegram account."""

    __tablename__ = "telegram_links"

    user_id: Mapped[uuid.UUID] = mapped_column(index=True)
    telegram_chat_id: Mapped[str] = mapped_column(index=True)
    telegram_user_id: Mapped[str] = mapped_column(index=True)
    active_tenant_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    active_session_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
