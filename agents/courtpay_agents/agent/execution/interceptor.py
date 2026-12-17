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
import uuid
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from courtpay_agents.agent.execution.types import PendingActionType, TaskPlan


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


def _reason_from_payload(payload: dict) -> str | None:
    """Read the failure reason out of a decoded tool payload."""
    return payload.get("message") or payload.get("error")


def _extract_failure_reason(result: Any) -> str | None:
    """Extract human-readable failure reason from tool result."""
    if isinstance(result, dict):
        return _reason_from_payload(result)

    if isinstance(result, str):
        try:
            parsed = json.loads(result)
        except (json.JSONDecodeError, AttributeError):
            return result[:200] if result else None
        return _reason_from_payload(parsed)

    return None


# ---- error classification (lesson matching lives downstream in loop.py) ----

_ERROR_TOKENS: list[tuple[str, tuple[str, ...]]] = [
    ("validation", ("validation", "must be", "invalid", "missing", "khong hop le")),
    ("not_found", ("not found", "does not exist", "khong tim thay", "404")),
    (
        "auth",
        ("forbidden", "unauthorized", "khong co quyen", "401", "403", "permission"),
    ),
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


def _session_execution_state(agent) -> dict | None:
    """Return the agent's execution_state dict, or None when unavailable."""
    if agent is None:
        return None
    if not hasattr(agent, "session_state") or agent.session_state is None:
        return None
    execution_state = agent.session_state.get("execution_state")
    if not execution_state:
        return None
    return execution_state


def _validated_task_plan(execution_state: dict) -> TaskPlan | None:
    """Rebuild the stored task plan, or None when it is absent/unusable."""
    raw_plan = execution_state.get("task_plan")
    if not raw_plan:
        return None
    try:
        if isinstance(raw_plan, dict):
            return TaskPlan.model_validate(raw_plan)
        return None
    except Exception:
        return None


def _maybe_advance_task_plan(tool_name: str, agent) -> None:
    """Auto-advance task plan when the current task's expected tool succeeds."""
    execution_state = _session_execution_state(agent)
    if execution_state is None:
        return

    task_plan = _validated_task_plan(execution_state)
    if task_plan is None:
        return

    current_task = task_plan.current_task
    if current_task is None or tool_name not in current_task.expected_tools:
        return

    # Mark completed and advance
    current_task.status = "completed"
    current_task.result_summary = f"Completed via {tool_name}"
    task_plan.advance()

    # Write back
    execution_state["task_plan"] = task_plan.model_dump(mode="json")


def _maybe_mark_task_failed(tool_name: str, agent) -> None:
    """Mark current task as failed when a tool fails."""
    execution_state = _session_execution_state(agent)
    if execution_state is None:
        return

    task_plan = _validated_task_plan(execution_state)
    if task_plan is None:
        return

    current_task = task_plan.current_task
    if current_task is None or tool_name not in current_task.expected_tools:
        return

    current_task.status = "failed"
    execution_state["task_plan"] = task_plan.model_dump(mode="json")


# Per-turn ledger of calls that already succeeded. A model that repeats the
# same call with the same arguments gets the answer it already has instead of
# a second request: hard-04 ran list_expenses three times and
# get_expense_detail three times in one turn, and expenses-01 called
# list_expenses twice before answering from the wrong row.
_TOOL_LEDGER_KEY = "tool_call_ledger"


def reset_tool_call_ledger(agent) -> None:
    """Pre-hook: a new turn starts with no calls behind it."""
    if getattr(agent, "session_state", None) is None:
        agent.session_state = {}
    agent.session_state[_TOOL_LEDGER_KEY] = {}


def _ledger(agent) -> dict | None:
    """The turn's call ledger, or None when the pre-hook did not run."""
    state = getattr(agent, "session_state", None)
    if not isinstance(state, dict):
        return None
    ledger = state.get(_TOOL_LEDGER_KEY)
    return ledger if isinstance(ledger, dict) else None


def _call_fingerprint(name: str, args: dict) -> str:
    return f"{name}:{json.dumps(args, sort_keys=True, default=str)}"


def _is_read_tool(name: str) -> bool:
    """True for the read-only catalogue; everything else may mutate state."""
    from courtpay_agents.agent.routing import READ_ONLY_TOOLS

    return name in READ_ONLY_TOOLS


_SAFE_DELIVERY_TOOLS = frozenset({"send_message", "send_photo", "send_bank_qr"})


def _write_confirmation_block(name: str, agent: Any) -> dict | None:
    """Refuse a write tool unless this turn is a user-confirmed write turn.

    The flag is set per turn in ``execution/loop.py`` before the agent runs.
    A missing attribute means the hook is being invoked directly (unit tests
    or legacy callers) and is allowed; real agent runs always set it.
    """
    if _is_read_tool(name) or name in _SAFE_DELIVERY_TOOLS:
        return None
    confirmed = getattr(agent, "_write_confirmed", None)
    if not isinstance(confirmed, bool) or confirmed:
        return None
    return _failure_envelope(
        "Chua có xác nhan cua nguoi dung cho thao tác ghi này. "
        "Đây KHÔNG phải lỗi tạm thời: KHÔNG gọi lại tool ghi trong lượt này. "
        "Hãy trả lời bằng bản xem xác nhận (hành động, thông tin record sẽ ghi) "
        "và hỏi user xác nhận; chỉ gọi tool ghi ở lượt sau khi user trả lời."
    )


def _duplicate_envelope(name: str) -> dict:
    return _failure_envelope(
        f"Đã gọi {name} với đúng tham số này trong lượt hiện tại. "
        "Dùng kết quả đã có, không gọi lại; nếu cần dữ liệu mới thì đổi tham số."
    )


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
    fingerprint = _call_fingerprint(name, args)
    ledger = _ledger(agent)
    # Only reads are deduped: a read repeated after a write must run again,
    # because the write changed what the read returns.
    is_read = _is_read_tool(name)
    if is_read and ledger is not None and fingerprint in ledger:
        return _duplicate_envelope(name)

    # Confirmation gate: writes require a user-confirmed turn. Placed before
    # preflight so an unconfirmed call never reaches validation/retry logic.
    confirmation_error = _write_confirmation_block(name, agent)
    if confirmation_error is not None:
        return confirmation_error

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
        if ledger is not None:
            if is_read:
                ledger[fingerprint] = True
            else:
                # A successful write invalidates every earlier read.
                ledger.clear()

    return result


def _failure_envelope(message: str) -> dict:
    """Build the pre-check failure envelope (same shape as MCP tool output)."""
    return {
        "success": False,
        "message": message,
        "data": None,
    }


def _pre_check_create_expense(args: dict) -> dict | None:
    """Validate `create_expense` args: total_amount must be a positive int."""
    total = args.get("total_amount")
    if not isinstance(total, int) or isinstance(total, bool) or total <= 0:
        return _failure_envelope(
            f"create_expense bị chặn: total_amount={total!r} không hợp lệ. "
            "Phải là số nguyên dương (VND) — đây là số tiền user yêu cầu cuối cùng, "
            "đã gồm discount / VAT / phí."
        )
    return None


# Keep in sync with backend/courtpay/shared/money.py and courtpay_mcp/money.py.
QUANTITY_STEP = Decimal("0.001")
MAX_LINE_QUANTITY = 100_000

# Keep in sync with backend/courtpay/schemas/line_item_slots.py.
MAX_LINE_SLOTS = 1_000


def _is_positive_int(value: Any) -> bool:
    """True for a real (non-bool) integer greater than zero."""
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _is_bounded_quantity(quantity: Decimal) -> bool:
    return quantity.is_finite() and 0 < quantity <= MAX_LINE_QUANTITY


def _parse_quantity(value: Any) -> Decimal | None:
    """A positive quantity with at most three decimals, else None."""
    try:
        quantity = Decimal(str(value))
    except (ArithmeticError, ValueError):
        return None
    if not _is_bounded_quantity(quantity):
        return None
    if quantity != quantity.quantize(QUANTITY_STEP):
        return None
    return quantity


def _line_subtotal(quantity: Decimal, unit_price: int) -> int:
    """Quantity × price, rounded half-up to whole VND."""
    return int((quantity * unit_price).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _is_valid_description(desc: Any) -> bool:
    """True for a non-empty string description."""
    return isinstance(desc, str) and bool(desc.strip())


def _declared_participants(source: dict) -> set[str]:
    declared: set[str] = set()
    for key in ("participant_names", "participant_ids"):
        values = source.get(key)
        if isinstance(values, list):
            declared.update(value for value in values if isinstance(value, str))
    return declared


def _participant_identifiers(item: dict, args: dict) -> set[str]:
    """The member names/ids that identify one line item's participants.

    The nearest declaration wins: a line item may narrow the participants
    with its own lists, otherwise the tool-level list applies.
    """
    for source in (item, args):
        declared = _declared_participants(source)
        if declared:
            return declared
    return set()


def _slot_split_error(idx: int, item: dict, args: dict) -> dict | None:
    line_split_type = item.get("split_type", args.get("split_type"))
    if line_split_type is not None and line_split_type != "equal":
        return _failure_envelope(
            f"line_items[{idx}].participant_slots chỉ dùng được với "
            f"split_type='equal' (nhận {line_split_type!r})."
        )
    return None


def _slot_header_error(idx: int, slots: object, item: dict, args: dict) -> dict | None:
    if slots is None:
        return None
    if not isinstance(slots, dict):
        return _failure_envelope(
            f"line_items[{idx}].participant_slots phải là dict "
            "{tên_hoặc_id: số_slot}."
        )
    if not slots:
        return None
    return _slot_split_error(idx, item, args)


def _is_uuid_string(value: str) -> bool:
    try:
        uuid.UUID(value)
    except (AttributeError, TypeError, ValueError):
        return False
    return True


def _declared_forms(declared: set[str]) -> tuple[set[str], set[str]]:
    declared_ids = {value for value in declared if _is_uuid_string(value)}
    return declared_ids, declared - declared_ids


def _key_form_allowed(
    key: str, declared_ids: set[str], declared_names: set[str]
) -> bool:
    # Names and ids are both accepted. Defer to MCP when the key uses the
    # form this line did not declare; only reject a same-form mismatch.
    if _is_uuid_string(key):
        return not declared_ids or key in declared_ids
    return not declared_names or key in declared_names


def _slot_key_error(idx: int, key: object, declared: set[str]) -> dict | None:
    if not isinstance(key, str) or not key.strip():
        return _failure_envelope(
            f"line_items[{idx}].participant_slots có key không hợp lệ: {key!r}."
        )
    if not declared:
        return None
    declared_ids, declared_names = _declared_forms(declared)
    if _key_form_allowed(key, declared_ids, declared_names):
        return None
    return _failure_envelope(
        f"line_items[{idx}].participant_slots['{key}'] không phải người "
        "tham gia của dòng này."
    )


def _slot_value_error(idx: int, key: str, value: object) -> dict | None:
    if (
        not isinstance(value, int)
        or isinstance(value, bool)
        or not 1 <= value <= MAX_LINE_SLOTS
    ):
        return _failure_envelope(
            f"line_items[{idx}].participant_slots['{key}']={value!r} không hợp "
            "lệ. Mỗi người cần số slot nguyên từ 1 đến 1000."
        )
    return None


def _slot_entry_error(
    idx: int, key: object, value: object, declared: set[str]
) -> dict | None:
    key_error = _slot_key_error(idx, key, declared)
    if key_error is not None:
        return key_error
    return _slot_value_error(idx, str(key), value)


def _slot_total_error(
    idx: int, slots: dict, declared: set[str], total_slots: int
) -> dict | None:
    missing = len(declared - set(slots)) if declared else 0
    if total_slots + missing > MAX_LINE_SLOTS:
        return _failure_envelope(
            f"line_items[{idx}].participant_slots có tổng "
            f"{total_slots + missing} slot, vượt quá giới hạn {MAX_LINE_SLOTS}."
        )
    return None


def _slot_entries_error(idx: int, slots: dict, declared: set[str]) -> dict | None:
    total_slots = 0
    for key, value in slots.items():
        error = _slot_entry_error(idx, key, value, declared)
        if error is not None:
            return error
        total_slots += value
    return _slot_total_error(idx, slots, declared, total_slots)


def _validate_line_item_slots(idx: int, item: dict, args: dict) -> dict | None:
    """Validate `participant_slots` on one `create_multi_line_expense` item."""
    slots = item.get("participant_slots")
    header_error = _slot_header_error(idx, slots, item, args)
    if header_error is not None:
        return header_error
    if slots is None or not slots:
        return None
    declared = _participant_identifiers(item, args)
    return _slot_entries_error(idx, slots, declared)


def _parse_line_item(idx: int, item: Any) -> tuple[dict | None, Decimal | None, int]:
    """Validate one `create_multi_line_expense` line item.

    Returns `(error_envelope_or_None, quantity, unit_price)`.
    """
    if not isinstance(item, dict):
        return (
            _failure_envelope(f"line_items[{idx}] không phải dict: {item!r}"),
            None,
            0,
        )
    desc = item.get("description")
    qty = _parse_quantity(item.get("quantity", 1))
    unit = item.get("unit_price")
    if not _is_valid_description(desc):
        return (
            _failure_envelope(f"line_items[{idx}].description rỗng hoặc sai kiểu."),
            None,
            0,
        )
    if not _is_positive_int(unit):
        return (
            _failure_envelope(
                f"line_items[{idx}].unit_price={unit!r} không hợp lệ. "
                "Phải là số nguyên dương (VND)."
            ),
            None,
            0,
        )
    if qty is None:
        return (
            _failure_envelope(
                f"line_items[{idx}].quantity={item.get('quantity', 1)!r} không "
                "hợp lệ. Phải là số dương, tối đa 3 chữ số thập phân."
            ),
            None,
            0,
        )
    return (None, qty, unit)


def _sum_line_items(line_items: list) -> tuple[int, dict | None]:
    """The computed total of the line items, or the first failure envelope."""
    computed_total = 0
    for idx, item in enumerate(line_items):
        error, qty, unit = _parse_line_item(idx, item)
        if error is not None:
            return 0, error
        assert qty is not None
        computed_total += _line_subtotal(qty, unit)
    return computed_total, None


def _first_slot_error(line_items: list, args: dict) -> dict | None:
    for idx, item in enumerate(line_items):
        error = _validate_line_item_slots(idx, item, args)
        if error is not None:
            return error
    return None


def _line_items_arg_error(line_items: object) -> dict | None:
    if not isinstance(line_items, list) or not line_items:
        return _failure_envelope(
            "create_multi_line_expense bị chặn: line_items rỗng hoặc sai kiểu. "
            "Phải là list các dòng {description, quantity, unit_price}."
        )
    return None


def _pre_check_create_multi_line_expense(args: dict) -> dict | None:
    """Validate `create_multi_line_expense` args: well-formed items, sum > 0."""
    line_items = args.get("line_items")
    arg_error = _line_items_arg_error(line_items)
    if arg_error is not None:
        return arg_error
    computed_total, error = _sum_line_items(line_items)
    if error is not None:
        return error
    slot_error = _first_slot_error(line_items, args)
    if slot_error is not None:
        return slot_error
    if computed_total <= 0:
        return _failure_envelope("Tổng line items phải > 0.")
    return None


def _pre_check_cash_out_args(tool_name: str, args: dict) -> dict | None:
    """Validate cash-out create args BEFORE the tool executes.

    Enforces the skill rule "user's stated final amount is the source of truth":
    - create_expense: total_amount must be a positive integer.
    - create_multi_line_expense: every line item must be well-formed
      (description str, unit_price int > 0, quantity > 0 with ≤3 decimals)
      and the
      computed sum must be > 0. Optional `participant_slots` must be an
      equal-split map of real int slots (1..1000 each, ≤1000 in total) keyed
      by the line item's declared participant names or ids.

    Returns a failure envelope if invalid, or None if OK.
    The envelope shape matches what MCP tools return so the LLM sees
    `success=false` and the recovery plan auto-saves.
    """
    if tool_name == "create_expense":
        return _pre_check_create_expense(args)

    if tool_name == "create_multi_line_expense":
        return _pre_check_create_multi_line_expense(args)

    return None
