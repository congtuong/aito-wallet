import uuid
from datetime import datetime, timezone, timedelta
from sqlalchemy import String, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base, BaseMixin

class TelegramLinkToken(Base, BaseMixin):
    """Temporary token for linking a user to their Telegram account."""

    __tablename__ = "telegram_link_tokens"

    token: Mapped[str] = mapped_column(String, index=True, unique=True)
    user_id: Mapped[uuid.UUID] = mapped_column(index=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)

    @property
    def is_expired(self) -> bool:
        return datetime.now(timezone.utc) > self.expires_at.replace(tzinfo=timezone.utc)
