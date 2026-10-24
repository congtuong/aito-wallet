"""User API key model for BYOK (Bring Your Own Key)."""

import uuid

from sqlalchemy.orm import Mapped, mapped_column

from courtpay_agents.models.base import Base, BaseMixin


class UserApiKey(Base, BaseMixin):
    """User-provided API key for a specific LLM provider."""

    __tablename__ = "user_api_keys"

    user_id: Mapped[uuid.UUID] = mapped_column(index=True)
    provider: Mapped[str] = mapped_column(index=True)  # "gemini", "openai", "anthropic", "openrouter"
    encrypted_key: Mapped[str]
