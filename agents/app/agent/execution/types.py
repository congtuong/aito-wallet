"""Typed execution state for resumable agent runs."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class PendingActionType(str, Enum):
    """Generic pending action categories."""

    CONFIRMATION = "confirmation"
    CLARIFICATION = "clarification"
    RETRYABLE_TOOL_PLAN = "retryable_tool_plan"


class PendingAction(BaseModel):
    """Structured pending action persisted with the session."""

    type: PendingActionType
    reason: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    attempts: int = 0
    max_attempts: int = 5


class ExecutionState(BaseModel):
    """Execution-specific state saved across turns."""

    pending_action: PendingAction | None = None

    @property
    def is_empty(self) -> bool:
        return self.pending_action is None
