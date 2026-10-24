"""Typed execution state for resumable agent runs."""

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class PendingActionType(str, Enum):
    """Generic pending action categories."""

    CONFIRMATION = "confirmation"
    CLARIFICATION = "clarification"
    RETRYABLE_TOOL_PLAN = "retryable_tool_plan"
    CORRECTION = "correction"


class PendingAction(BaseModel):
    """Structured pending action persisted with the session."""

    type: PendingActionType
    reason: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    attempts: int = 0
    max_attempts: int = 5


TaskStatus = Literal["pending", "in_progress", "completed", "failed", "blocked"]


class Task(BaseModel):
    """A single unit of work in a task plan."""

    id: str = Field(default="", description="Stable task identifier")
    description: str = Field(description="What this task does, in Vietnamese")
    expected_tools: list[str] = Field(default_factory=list, description="Tool names that would fulfill this task")
    status: TaskStatus = Field(default="pending", description="Task lifecycle state")
    result_summary: str | None = Field(default=None, description="Brief result after completion")


class TaskPlan(BaseModel):
    """Structured plan for executing a multi-step user request."""

    tasks: list[Task] = Field(default_factory=list, description="Ordered list of tasks")
    current_task_index: int = Field(default=0, ge=0, description="Index of current active task")
    original_intent: str = Field(default="", description="User request that created this plan")

    @property
    def current_task(self) -> Task | None:
        if 0 <= self.current_task_index < len(self.tasks):
            return self.tasks[self.current_task_index]
        return None

    @property
    def is_complete(self) -> bool:
        return len(self.tasks) > 0 and all(t.status == "completed" for t in self.tasks)

    @property
    def has_failed(self) -> bool:
        return any(t.status == "failed" for t in self.tasks)

    @property
    def pending_count(self) -> int:
        return sum(1 for t in self.tasks if t.status == "pending")

    def advance(self) -> bool:
        """Move to next pending task. Returns True if advanced."""
        for i in range(self.current_task_index + 1, len(self.tasks)):
            if self.tasks[i].status == "pending":
                self.current_task_index = i
                return True
        return False

    def mark_current_completed(self, result_summary: str | None = None) -> bool:
        """Mark current task completed and advance. Returns True if advanced."""
        task = self.current_task
        if task is None:
            return False
        task.status = "completed"
        if result_summary:
            task.result_summary = result_summary
        return self.advance()

    def mark_current_failed(self, reason: str | None = None) -> None:
        """Mark current task failed."""
        task = self.current_task
        if task is None:
            return
        task.status = "failed"
        if reason:
            task.result_summary = reason


class ExecutionState(BaseModel):
    """Execution-specific state saved across turns."""

    pending_action: PendingAction | None = None
    task_plan: TaskPlan | None = None

    @property
    def is_empty(self) -> bool:
        no_pending = self.pending_action is None
        no_plan = self.task_plan is None or self.task_plan.is_complete
        return no_pending and no_plan
