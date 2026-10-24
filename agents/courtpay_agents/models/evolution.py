"""Models for self-evolution trace logging and mutation review."""

import json
import uuid

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from courtpay_agents.models.base import Base, BaseMixin


class ExecutionTrace(Base, BaseMixin):
    """Log of every agent run for self-evolution analysis."""

    __tablename__ = "execution_traces"

    tenant_id: Mapped[uuid.UUID] = mapped_column(index=True)
    member_id: Mapped[uuid.UUID] = mapped_column(index=True)
    session_id: Mapped[str] = mapped_column(index=True)
    user_intent: Mapped[str | None] = mapped_column(Text, default=None)
    _tools_called: Mapped[str | None] = mapped_column(Text, name="tools_called", default=None)
    final_response: Mapped[str | None] = mapped_column(Text, default=None)
    success: Mapped[bool | None] = mapped_column(default=None)
    token_count: Mapped[int | None] = mapped_column(Integer, default=None)
    latency_ms: Mapped[int | None] = mapped_column(Integer, default=None)
    _reflection: Mapped[str | None] = mapped_column(Text, name="reflection", default=None)

    @property
    def tools_called(self) -> list | None:
        if not self._tools_called:
            return None
        try:
            return json.loads(self._tools_called)
        except (json.JSONDecodeError, TypeError):
            return None

    @tools_called.setter
    def tools_called(self, value: list | None) -> None:
        self._tools_called = json.dumps(value) if value else None

    @property
    def reflection(self) -> dict | None:
        if not self._reflection:
            return None
        try:
            return json.loads(self._reflection)
        except (json.JSONDecodeError, TypeError):
            return None

    @reflection.setter
    def reflection(self, value: dict | None) -> None:
        self._reflection = json.dumps(value) if value else None


class ProposedMutation(Base, BaseMixin):
    """Human-review queue for proposed prompt/skill mutations."""

    __tablename__ = "proposed_mutations"

    tenant_id: Mapped[uuid.UUID] = mapped_column(index=True)
    mutation_type: Mapped[str] = mapped_column(String(32))
    target: Mapped[str] = mapped_column(String(128))
    reason: Mapped[str] = mapped_column(Text)
    current_value: Mapped[str | None] = mapped_column(Text, default=None)
    proposed_value: Mapped[str] = mapped_column(Text)
    pareto_score: Mapped[float] = mapped_column(default=0.0)
    success_rate_delta: Mapped[float | None] = mapped_column(default=None)
    token_delta: Mapped[float | None] = mapped_column(default=None)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    reviewed_at: Mapped[str | None] = mapped_column(DateTime, default=None)
    reviewed_by: Mapped[str | None] = mapped_column(String(64), default=None)
