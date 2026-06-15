"""Code-enforced tool interception for Hermes-style runtime recovery.

Sync tool hook that auto-saves retryable plans on failure and auto-advances
task plans on success — bypassing LLM compliance entirely.
"""

import asyncio
import json
from typing import Any

from app.agent.execution.reflection import _classify_error
from app.agent.execution.retry import (
    build_retry_prompt,
    find_matching_lesson,
    parse_corrected_args,
)
from app.agent.execution.types import PendingAction, PendingActionType, TaskPlan, TaskStatus
from app.agent.memory.setup import get_llm_extractor
from app.config import settings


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


async def _maybe_retry_with_lesson(
    name: str,
    function: Any,
    args: dict,
    original_result: Any,
    agent: Any,
) -> Any:
    """Lesson-aware + blind retry. Returns new result if retry succeeded, else original.

    Logic:
      1. Gate: agent + profile_store + user_id + LLM available + retry not yet used.
      2. Classify error → look up matching learned_lesson (if any).
      3. Build prompt (with lesson or blind), call LLM, parse corrected args.
      4. Re-execute function(**corrected_args). If new result is success, return it.
      5. Else return original failure (caller records it as before).
      6. Mark session_state["retry_used"] = True (max 1 retry per turn).
    """
    if not settings.ENABLE_LESSON_RETRY or agent is None:
        return original_result

    ss = getattr(agent, "session_state", None) or {}
    if ss.get("retry_used"):
        return original_result

    ctx = getattr(agent, "context", None) or {}
    store = ctx.get("profile_store")
    user_id = ctx.get("user_id")
    if store is None or not user_id:
        return original_result

    # Fetch profile + lessons
    try:
        profile = await store.get(user_id)
    except Exception:
        return original_result

    error_hint = _extract_failure_reason(original_result)
    error_class = _classify_error(error_hint)
    failed_call = {
        "name": name,
        "args": args,
        "error_class": error_class,
        "error_hint": error_hint,
    }
    lesson = find_matching_lesson(failed_call, profile.learned_lessons or [])

    # Need LLM to parse corrected args
    llm_extractor = get_llm_extractor()
    if llm_extractor is None or not hasattr(llm_extractor, "_call"):
        return original_result

    prompt = build_retry_prompt(failed_call, lesson=lesson)
    try:
        raw = await llm_extractor._call(prompt)
    except Exception:
        return original_result

    corrected = parse_corrected_args(raw, args)
    if corrected is None or corrected == args:
        # LLM said no fix possible, or returned identical args → give up
        ss["retry_used"] = True
        return original_result

    # Re-execute with corrected args
    try:
        new_result = function(**corrected)
        if asyncio.iscoroutine(new_result):
            new_result = await new_result
    except Exception:
        # Retry raised — fall back to original failure
        ss["retry_used"] = True
        return original_result

    ss["retry_used"] = True
    # If the retry succeeded, return the new result; else return the original failure
    if isinstance(new_result, dict) and new_result.get("success") is not False:
        return new_result
    return original_result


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
        # Try lesson-aware + blind retry before declaring failure
        retried = await _maybe_retry_with_lesson(name, function, args, result, agent)
        if retried is not result:
            # Retry changed the outcome — use the new result for downstream hooks
            result = retried
        if _is_recoverable_failure(result):
            _maybe_save_retryable_plan(name, args, result, agent)
            _maybe_mark_task_failed(name, agent)
        else:
            _maybe_advance_task_plan(name, agent)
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
