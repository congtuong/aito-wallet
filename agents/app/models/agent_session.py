"""Agent session model."""

import json
import uuid

<<<<<<< Updated upstream
from sqlalchemy import Text, DateTime, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, validates
=======
from sqlalchemy import Boolean, Text, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column
>>>>>>> Stashed changes

from app.models.base import Base, BaseMixin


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
    channel: Mapped[str] = mapped_column(default="web")  # "web" or "telegram"
    name: Mapped[str | None] = mapped_column(default=None, nullable=True)
<<<<<<< Updated upstream
    external_session_key: Mapped[str | None] = mapped_column(default=None, nullable=True, index=True)
=======
    external_session_id: Mapped[str | None] = mapped_column(default=None, nullable=True, index=True)
    is_shared: Mapped[bool] = mapped_column(Boolean, default=False)
>>>>>>> Stashed changes
    _messages: Mapped[str] = mapped_column(Text, name="messages", default="")
    updated_at: Mapped[str] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    @property
    def messages(self) -> list:
        """Get messages as list."""
        if not self._messages:
            return []
        try:
            return json.loads(self._messages)
        except (json.JSONDecodeError, TypeError):
            return []

    @messages.setter
    def messages(self, value: list) -> None:
        """Set messages from list."""
        self._messages = json.dumps(value) if value else ""
