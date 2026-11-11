"""User API key model for BYOK (Bring Your Own Key)."""

import uuid

from sqlalchemy import String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from courtpay_agents.models.base import Base, BaseMixin
from courtpay_agents.models.user_skill_profile import _JsonSerializedDict


class UserApiKey(Base, BaseMixin):
    """User-provided API key for a specific LLM provider."""

    __tablename__ = "user_api_keys"

    user_id: Mapped[uuid.UUID] = mapped_column(index=True)
    provider: Mapped[str] = mapped_column(index=True)
    model: Mapped[str | None] = mapped_column(String, nullable=True)
    config: Mapped[dict] = mapped_column(
        _JsonSerializedDict().with_variant(JSONB(), "postgresql"),
        default=dict,
        nullable=False,
    )
    encrypted_credentials: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Legacy single-key column; new writes use encrypted_credentials.
    encrypted_key: Mapped[str | None] = mapped_column(Text, nullable=True)
