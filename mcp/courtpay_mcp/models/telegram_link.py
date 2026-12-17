"""Telegram link model aligned with the backend schema."""

import uuid

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from courtpay_mcp.models.base import Base, BaseMixin


class TelegramLink(Base, BaseMixin):
    __tablename__ = "telegram_links"

    user_id: Mapped[uuid.UUID] = mapped_column(index=True)
    telegram_chat_id: Mapped[str] = mapped_column(String, index=True)
    telegram_user_id: Mapped[str] = mapped_column(String, index=True)
    active_tenant_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    active_session_id: Mapped[uuid.UUID | None] = mapped_column(
        nullable=True, index=True
    )
