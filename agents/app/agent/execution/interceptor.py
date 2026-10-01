"""Code-enforced tool interception for runtime recovery.

Tool hook that:
  - pre-validates cash-out tool args (LLM-proof safety net)
  - auto-saves retryable plans on failure (LLM-bypass)
  - auto-advances task plans on success (LLM-bypass)
  - annotates retryable plans with the failure's error_class + error_hint
    so the lesson-aware retry path in `loop.py` can match against the user's
    `learned_lessons` from the cortexmem `UserProfileStore`.

The retry path is two-stage:
  1. Lesson-aware (loop.py): if `learned_lessons` contains an entry whose text
     matches the failure's error_class, prompt LLM with the lesson + failed
     call to obtain corrected args (`app/agent/execution/retry.py`).
  2. Blind retry: if no lesson (or LLM unavailable), re-execute original
     args once to catch deterministic errors (e.g. member created between
     calls). Bounded by `attempts`/`max_attempts` in the plan.
"""

import asyncio
import json
from typing import Any

from app.agent.execution.types import PendingActionType, TaskPlan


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


# ---- error classification (lesson matching lives downstream in loop.py) ----

_ERROR_TOKENS: list[tuple[str, tuple[str, ...]]] = [
    ("validation", ("validation", "must be", "invalid", "missing", "khong hop le")),
    ("not_found", ("not found", "does not exist", "khong tim thay", "404")),
    ("auth", ("forbidden", "unauthorized", "khong co quyen", "401", "403", "permission")),
    ("conflict", ("already exists", "duplicate", "conflict", "409")),
]


def _classify_error(reason: str | None) -> str:
    """Map failure reason to a coarse error_class used for lesson matching."""
    if not reason:
        return "unknown"
    h = reason.lower()
    for cls, tokens in _ERROR_TOKENS:
        for t in tokens:
            if t in h:
                return cls
    return "unknown"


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
    error_class = _classify_error(reason)

    failed_call = {
        "name": tool_name,
        "args": tool_args,
        "error_class": error_class,
        "error_hint": reason,
    }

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
            "error_class": error_class,
            "failed_call": failed_call,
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
        "error_class": error_class,
        "failed_call": failed_call,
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
    # Pre-flight: cash-out tools must be well-formed BEFORE the tool runs.
    # Skill-level rules apply, but this is the LLM-proof safety net.
    preflight_error = _pre_check_cash_out_args(name, args)
    if preflight_error is not None:
        _maybe_save_retryable_plan(name, args, preflight_error, agent)
        return preflight_error

    result = function(**args)
    if asyncio.iscoroutine(result):
        result = await result

    if _is_recoverable_failure(result):
        _maybe_save_retryable_plan(name, args, result, agent)
        _maybe_mark_task_failed(name, agent)
    else:
        _maybe_advance_task_plan(name, agent)

    return result


def _pre_check_cash_out_args(tool_name: str, args: dict) -> dict | None:
    """Validate cash-out create args BEFORE the tool executes.

    Enforces the skill rule "user's stated final amount is the source of truth":
    - create_expense: total_amount must be a positive integer.
    - create_multi_line_expense: every line item must be well-formed
      (description str, unit_price int > 0, quantity int > 0) and the
      computed sum must be > 0.

    Returns a failure envelope if invalid, or None if OK.
    The envelope shape matches what MCP tools return so the LLM sees
    `success=false` and the recovery plan auto-saves.
    """
    if tool_name == "create_expense":
        total = args.get("total_amount")
        if not isinstance(total, int) or isinstance(total, bool) or total <= 0:
            return {
                "success": False,
                "message": (
                    f"create_expense bị chặn: total_amount={total!r} không hợp lệ. "
                    "Phải là số nguyên dương (VND) — đây là số tiền user yêu cầu cuối cùng, "
                    "đã gồm discount / VAT / phí."
                ),
                "data": None,
            }
        return None

    if tool_name == "create_multi_line_expense":
        line_items = args.get("line_items")
        if not isinstance(line_items, list) or not line_items:
            return {
                "success": False,
                "message": (
                    "create_multi_line_expense bị chặn: line_items rỗng hoặc sai kiểu. "
                    "Phải là list các dòng {description, quantity, unit_price}."
                ),
                "data": None,
            }
        computed_total = 0
        for idx, item in enumerate(line_items):
            if not isinstance(item, dict):
                return {
                    "success": False,
                    "message": f"line_items[{idx}] không phải dict: {item!r}",
                    "data": None,
                }
            desc = item.get("description")
            qty = item.get("quantity", 1)
            unit = item.get("unit_price")
            if not isinstance(desc, str) or not desc.strip():
                return {
                    "success": False,
                    "message": f"line_items[{idx}].description rỗng hoặc sai kiểu.",
                    "data": None,
                }
            if not isinstance(unit, int) or isinstance(unit, bool) or unit <= 0:
                return {
                    "success": False,
                    "message": (
                        f"line_items[{idx}].unit_price={unit!r} không hợp lệ. "
                        "Phải là số nguyên dương (VND)."
                    ),
                    "data": None,
                }
            if not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0:
                return {
                    "success": False,
                    "message": (
                        f"line_items[{idx}].quantity={qty!r} không hợp lệ. "
                        "Phải là số nguyên dương."
                    ),
                    "data": None,
                }
            computed_total += qty * unit
        if computed_total <= 0:
            return {
                "success": False,
                "message": "Tổng line items phải > 0.",
                "data": None,
            }
        return None

    return None
