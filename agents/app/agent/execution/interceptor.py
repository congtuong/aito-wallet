"""Code-enforced tool interception for Hermes-style runtime recovery.

Sync tool hook that auto-saves retryable plans on failure and auto-advances
task plans on success — bypassing LLM compliance entirely.
"""

import asyncio
import json
from typing import Any

from app.agent.execution.types import PendingAction, PendingActionType, TaskPlan, TaskStatus


def _is_recoverable_failure(result: Any) -> bool:
    """Check if a tool result indicates a recoverable failure."""
    if isinstance(result, dict):
        return result.get("success") is False

    if isinstance(result, str):
        try:
            parsed = json.loads(result)
            return parsed.get("success") is False
        except (json.JSONDecodeError, AttributeError):
            return False

    return False


def _extract_failure_reason(result: Any) -> str | None:
    """Extract human-readable failure reason from tool result."""
    if isinstance(result, dict):
        return result.get("message") or result.get("error")

    if isinstance(result, str):
        try:
            parsed = json.loads(result)
            return parsed.get("message") or parsed.get("error")
        except (json.JSONDecodeError, AttributeError):
            return result[:200] if result else None

    return None


def _get_execution_state(agent) -> dict:
    """Get or create execution_state dict inside agent.session_state."""
    if not hasattr(agent, "session_state") or agent.session_state is None:
        agent.session_state = {}
    if "execution_state" not in agent.session_state:
        agent.session_state["execution_state"] = {}
    return agent.session_state["execution_state"]


def _maybe_save_retryable_plan(
    tool_name: str,
    tool_args: dict,
    result: Any,
    agent,
) -> None:
    """Auto-save a retryable_tool_plan when a tool fails."""
    if agent is None:
        return

    execution_state = _get_execution_state(agent)
    reason = _extract_failure_reason(result)

    # Check for existing retryable plan
    existing = execution_state.get("pending_action")
    if existing and existing.get("type") == PendingActionType.RETRYABLE_TOOL_PLAN.value:
        attempts = existing.get("attempts", 0) + 1
        max_attempts = existing.get("max_attempts", 5)

        if attempts >= max_attempts:
            execution_state["pending_action"] = None
            return

        execution_state["pending_action"] = {
            "type": PendingActionType.RETRYABLE_TOOL_PLAN.value,
            "reason": reason,
            "payload": {
                **existing.get("payload", {}),
                "failed_tool": tool_name,
                "failed_args": tool_args,
            },
            "attempts": attempts,
            "max_attempts": max_attempts,
        }
        return

    # Fresh failure — create new retryable plan
    execution_state["pending_action"] = {
        "type": PendingActionType.RETRYABLE_TOOL_PLAN.value,
        "reason": reason,
        "payload": {
            "failed_tool": tool_name,
            "failed_args": tool_args,
        },
        "attempts": 1,
        "max_attempts": 5,
    }


def _maybe_advance_task_plan(tool_name: str, agent) -> None:
    """Auto-advance task plan when the current task's expected tool succeeds."""
    if agent is None:
        return
    if not hasattr(agent, "session_state") or agent.session_state is None:
        return

    execution_state = agent.session_state.get("execution_state")
    if not execution_state:
        return

    raw_plan = execution_state.get("task_plan")
    if not raw_plan:
        return

    try:
        if isinstance(raw_plan, dict):
            task_plan = TaskPlan.model_validate(raw_plan)
        else:
            return
    except Exception:
        return

    current_task = task_plan.current_task
    if current_task is None:
        return

    # Only advance if this tool was expected for the current task
    if tool_name not in current_task.expected_tools:
        return

    # Mark completed and advance
    current_task.status = "completed"
    current_task.result_summary = f"Completed via {tool_name}"
    task_plan.advance()

    # Write back
    execution_state["task_plan"] = task_plan.model_dump(mode="json")


def _maybe_mark_task_failed(tool_name: str, agent) -> None:
    """Mark current task as failed when a tool fails."""
    if agent is None:
        return
    if not hasattr(agent, "session_state") or agent.session_state is None:
        return

    execution_state = agent.session_state.get("execution_state")
    if not execution_state:
        return

    raw_plan = execution_state.get("task_plan")
    if not raw_plan:
        return

    try:
        if isinstance(raw_plan, dict):
            task_plan = TaskPlan.model_validate(raw_plan)
        else:
            return
    except Exception:
        return

    current_task = task_plan.current_task
    if current_task is None:
        return

    if tool_name not in current_task.expected_tools:
        return

    current_task.status = "failed"
    execution_state["task_plan"] = task_plan.model_dump(mode="json")


async def intercept_tool_result(
    name: str,
    function,
    args: dict,
    agent=None,
) -> Any:
    """Tool hook: intercept tool result for code-enforced recovery.

    Signature matches Agno's tool hook API:
    - name: tool name
    - function: next_func in chain (call to execute actual tool)
    - args: tool arguments dict
    - agent: Agent instance (injected by Agno if param exists)
    """
    result = function(**args)
    if asyncio.iscoroutine(result):
        result = await result

    if _is_recoverable_failure(result):
        _maybe_save_retryable_plan(name, args, result, agent)
        _maybe_mark_task_failed(name, agent)
    else:
        _maybe_advance_task_plan(name, agent)

    return result
