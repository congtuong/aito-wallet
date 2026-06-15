"""Post-run reflection for Hermes-style learning.

Async post-hook that:
  - Analyzes tool call patterns (success/failure)
  - Records structured reflections in agent session state
  - Ingests into CortexMem vector memory
  - Writes back per-user MemoryNote updates (A-Mem style)
  - Captures failure notes, workflow notes, trajectory notes, lessons
  - Auto-updates `last_used_bank_config_id` and `auto_settle_after_close`

Profile writes are best-effort. A failure here MUST NOT break the agent run.
"""
import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from app.agent.execution.types import PendingActionType
from app.agent.memory.setup import get_llm_extractor, get_profile_store
from app.agent.evolution.tracer import TraceLogger
from app.database import async_session_maker
from cortexmem.note_evolution import upsert_note as _evolve_upsert_note
from cortexmem.profile_store import MemoryNote


# ---- Error classification (keyword-match) ----

_ERROR_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("validation", ("validation", "must be", "phải là", "không hợp lệ", "invalid", "missing", "thiếu")),
    ("not_found", ("not found", "không tìm thấy", "does not exist", "404")),
    ("auth", ("forbidden", "unauthorized", "không có quyền", "401", "403", "permission")),
    ("conflict", ("already exists", "đã tồn tại", "duplicate", "conflict", "409")),
]


def _classify_error(hint: str | None) -> str:
    """Map an error message to a coarse error class. Returns "unknown" if no match."""
    if not hint:
        return "unknown"
    h = hint.lower()
    for cls, patterns in _ERROR_PATTERNS:
        for p in patterns:
            if p in h:
                return cls
    return "unknown"


def _fingerprint_args(args: dict[str, Any]) -> str:
    """Deterministic short hash of args keys + values (no PII)."""
    try:
        serialized = json.dumps(
            dict(sorted((str(k), v) for k, v in (args or {}).items())),
            sort_keys=True,
            default=str,
            ensure_ascii=False,
        )
    except Exception:
        serialized = repr(args)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:16]


def _args_safely(call: dict[str, Any]) -> dict[str, Any]:
    """Pull args dict from a tool call summary, default to empty."""
    args = call.get("args")
    return args if isinstance(args, dict) else {}


def _user_intent(messages: list[Any] | None) -> str:
    """Extract latest user intent from message history."""
    if not messages:
        return ""
    for message in reversed(messages):
        if getattr(message, "role", None) == "user":
            content = getattr(message, "content", None)
            if content:
                return str(content).strip()
    return ""


# Public alias for backward compat (tests import this name).
_extract_user_intent = _user_intent


def _is_tool_success(result: str | None) -> bool:
    """Parse tool result string/dict for success flag."""
    if not result:
        return True
    if isinstance(result, dict):
        return result.get("success") is not False
    try:
        parsed = json.loads(result)
        return parsed.get("success") is not False
    except (json.JSONDecodeError, TypeError):
        return True


def _extract_error_hint(result: str | None) -> str | None:
    """Extract error message from tool result."""
    if not result:
        return None
    if isinstance(result, dict):
        return result.get("message") or result.get("error")
    try:
        parsed = json.loads(result)
        return parsed.get("message") or parsed.get("error")
    except (json.JSONDecodeError, TypeError):
        return result[:200] if result else None


def _summarize_tool_calls(tools: list[Any] | None) -> list[dict[str, Any]]:
    """Summarize tool executions for reflection."""
    if not tools:
        return []
    summary = []
    for tool in tools:
        tool_name = getattr(tool, "tool_name", None) or "unknown"
        tool_args = getattr(tool, "tool_args", None) or {}
        result = getattr(tool, "result", None)
        has_error = getattr(tool, "tool_call_error", False) is True
        success = not has_error and _is_tool_success(result)
        summary.append({
            "name": tool_name,
            "args": tool_args,
            "success": success,
            "error_hint": None if success else _extract_error_hint(result),
        })
    return summary


def _count_recovery_attempts(session_state: dict[str, Any] | None) -> int:
    """Count recovery attempts from session state."""
    if not session_state:
        return 0
    execution_state = session_state.get("execution_state", {})
    pending = execution_state.get("pending_action")
    if pending and pending.get("type") == PendingActionType.RETRYABLE_TOOL_PLAN.value:
        return pending.get("attempts", 0)
    return 0


def _build_reflection_record(
    run_output: Any,
    tool_summary: list[dict[str, Any]],
    recovery_attempts: int,
) -> dict[str, Any]:
    """Build a structured reflection record."""
    failures = [t for t in tool_summary if not t["success"]]
    success = len(failures) == 0
    return {
        "run_id": getattr(run_output, "run_id", None),
        "session_id": getattr(run_output, "session_id", None),
        "user_intent": _user_intent(getattr(run_output, "messages", None)),
        "tools_called": tool_summary,
        "success": success,
        "failures": [
            {"tool": f["name"], "reason": f["error_hint"]} for f in failures
        ],
        "recovery_attempts": recovery_attempts,
        "skill_suggestion": None,
        "created_at": None,
    }


# ---- Failure / workflow / trajectory note builders ----

def _build_failure_note(call: dict[str, Any]) -> MemoryNote:
    """Build a `failure` MemoryNote from a failed tool call summary."""
    err_hint = call.get("error_hint") or ""
    error_class = _classify_error(err_hint)
    err_sig = (err_hint[:80] or "unknown").strip().lower()
    fp = _fingerprint_args(_args_safely(call))
    name = f"{call.get('name', 'unknown')}::{err_sig[:30]}"
    return MemoryNote(
        kind="failure",
        name=name,
        content=err_hint[:200] or "unknown error",
        importance=0.5,
        error_class=error_class,
        error_signature=err_sig,
        args_fingerprint=fp,
        embedding_hint=f"failure: {call.get('name')} {error_class} {err_sig}",
    )


def _build_workflow_note(
    reflection: dict[str, Any],
    tool_summary: list[dict[str, Any]],
) -> MemoryNote:
    """Build a `workflow` note from a successful multi-tool run (tool_count >= 2)."""
    steps = [t["name"] for t in tool_summary if t.get("success")]
    intent = (reflection.get("user_intent") or "")[:60]
    return MemoryNote(
        kind="workflow",
        name=f"workflow::{intent[:30]}",
        content=f"intent: {intent}\nsteps: {' -> '.join(steps)}",
        importance=0.6,
        workflow_steps=steps,
        success_count=1,
        decay_profile="procedural",
        embedding_hint=f"workflow: {intent} {' '.join(steps)}",
    )


def _build_trajectory_note(
    reflection: dict[str, Any],
    tool_summary: list[dict[str, Any]],
    final_response: str,
) -> MemoryNote:
    """Build a `pattern` note from a successful multi-tool run (tool_count >= 3).

    Higher base importance than workflow; treated as a proven trajectory.
    """
    steps = [t["name"] for t in tool_summary if t.get("success")]
    intent = (reflection.get("user_intent") or "")[:80]
    return MemoryNote(
        kind="pattern",
        name=f"trajectory::{intent[:30]}",
        content=f"intent: {intent}\noutcome: {final_response[:200]}\nkey steps: {' -> '.join(steps)}",
        importance=0.7,
        workflow_steps=steps,
        success_count=1,
        decay_profile="procedural",
        embedding_hint=f"trajectory: {intent} {' '.join(steps)}",
    )


# ---- Main entry point ----

async def reflect_on_run(
    run_output: Any,
    agent=None,
    session=None,
    **kwargs: Any,
) -> None:
    """Post-hook: reflect on completed run and store learnings."""
    if agent is None:
        return
    if not hasattr(agent, "session_state") or agent.session_state is None:
        agent.session_state = {}

    tool_summary = _summarize_tool_calls(getattr(run_output, "tools", None))
    recovery_attempts = _count_recovery_attempts(getattr(run_output, "session_state", None))
    reflection = _build_reflection_record(run_output, tool_summary, recovery_attempts)
    final_response = _extract_final_response(run_output)
    reflection["final_response"] = final_response

    # Append to execution_state.reflections list
    if "execution_state" not in agent.session_state:
        agent.session_state["execution_state"] = {}
    if "reflections" not in agent.session_state["execution_state"]:
        agent.session_state["execution_state"]["reflections"] = []
    agent.session_state["execution_state"]["reflections"].append(reflection)

    # Ingest into CortexMem
    memory_manager = _get_memory_manager(agent)
    if memory_manager:
        member_id = _get_member_id(agent)
        tenant_id = _get_tenant_id(agent)
        session_id = str(getattr(run_output, "session_id", "") or "")
        reflection["session_id"] = session_id

        llm_extractor = get_llm_extractor()
        llm_extract = None
        if llm_extractor is not None:
            llm_extract = llm_extractor.extract_semantic

        try:
            await memory_manager.ingest(
                reflection, member_id=member_id, tenant_id=tenant_id, llm_extract=llm_extract
            )
        except Exception:
            pass

        # Ghost memory: failure followed by recovery
        failures = [t for t in tool_summary if not t["success"]]
        if failures and recovery_attempts > 0:
            success_tools = [t for t in tool_summary if t["success"]]
            try:
                await memory_manager.ingest_ghost(
                    session_id=session_id,
                    member_id=member_id,
                    tenant_id=tenant_id,
                    failure_tool=failures[0],
                    recovery_tools=success_tools[-3:] if success_tools else [],
                    ghost_type="retry",
                )
            except Exception:
                pass

    # Write back to UserSkillProfile: A-Mem style note upserts
    await _write_back_profile(agent, tool_summary, reflection, final_response)

    # Trace log
    try:
        tid = _resolve_uuid(_get_tenant_id(agent))
        mid = _resolve_uuid(_get_member_id(agent))
        tracer = TraceLogger()
        if session is not None:
            await tracer.log(
                session,
                tenant_id=tid,
                member_id=mid,
                session_id=str(getattr(run_output, "session_id", "") or ""),
                user_intent=reflection.get("user_intent"),
                tools_called=reflection.get("tools_called"),
                final_response=final_response,
                success=reflection.get("success"),
                reflection=reflection,
            )
        else:
            async with async_session_maker() as db_session:
                await tracer.log(
                    db_session,
                    tenant_id=tid,
                    member_id=mid,
                    session_id=str(getattr(run_output, "session_id", "") or ""),
                    user_intent=reflection.get("user_intent"),
                    tools_called=reflection.get("tools_called"),
                    final_response=final_response,
                    success=reflection.get("success"),
                    reflection=reflection,
                )
    except Exception:
        pass


# ---- Write-back (note graph + bank config + auto-settle) ----

# Tools whose args carry people/category signals we want to track.
_PROFILE_LEARN_TOOLS = {
    "create_expense",
    "create_multi_line_expense",
    "validate_cash_out",
}

# Tools whose success patches `last_used_bank_config_id`.
_BANK_CONFIG_TOOLS = {
    "generate_bank_transfer_qr",
    "settle_all_debts",
    "confirm_settlement",
    "send_bank_qr",
}


async def _write_back_profile(
    agent: Any,
    tool_summary: list[dict[str, Any]],
    reflection: dict[str, Any] | None = None,
    final_response: str = "",
) -> None:
    """A-Mem style write-back. Builds notes from tool calls, calls upsert_note.

    Also patches:
      - last_used_bank_config_id on successful bank-config tools
      - auto_settle_after_close from user reply signal on close_expense
      - observed_patterns from LLMExtractor output (if any)
    """
    profile_store = _get_profile_store(agent)
    if profile_store is None:
        return
    user_id = _get_user_id(agent)
    if not user_id:
        return

    now = datetime.now(timezone.utc)

    # 1. Per-tool notes (A-Mem style: evolve with cosine links + cascade).
    # Use the orchestrator so linked notes form and related notes evolve.
    # The orchestrator falls back to hash embedding (no LLM) when extractor absent.
    llm_extractor = get_llm_extractor()
    for call in tool_summary:
        try:
            note = _note_for_call(call, reflection, now)
            if note is not None:
                # Get current profile, run evolution, persist via store.save
                profile = await profile_store.get(user_id)
                await _evolve_upsert_note(
                    profile, note, store=profile_store, user_id=user_id,
                    llm_extractor=llm_extractor, now=now,
                )
        except Exception:
            continue

    # 1b. Mirror success-tool counter writes to legacy fields (backward compat).
    # The old _write_back_profile bumped common_participants / common_categories;
    # legacy tests + older prompt consumers still read those.
    for call in tool_summary:
        if not call.get("success"):
            continue
        if call.get("name") not in _PROFILE_LEARN_TOOLS:
            continue
        args = _args_safely(call)
        try:
            paid_by = args.get("paid_by_name")
            if isinstance(paid_by, str) and paid_by:
                await profile_store.increment_counter(
                    user_id, "common_participants", paid_by, by=1
                )
            category = args.get("category")
            if isinstance(category, str) and category:
                await profile_store.increment_counter(
                    user_id, "common_categories", category, by=1
                )
            participants = args.get("participant_names")
            if isinstance(participants, list):
                for p in participants:
                    if isinstance(p, str) and p:
                        await profile_store.increment_counter(
                            user_id, "common_participants", p, by=1
                        )
        except Exception:
            continue

    # 2. Workflow / trajectory (multi-tool success)
    successes = [t for t in tool_summary if t.get("success")]
    if len(successes) >= 3 and all(s.get("success") for s in tool_summary):
        try:
            trajectory = _build_trajectory_note(reflection, tool_summary, final_response)
            profile = await profile_store.get(user_id)
            await _evolve_upsert_note(
                profile, trajectory, store=profile_store, user_id=user_id,
                llm_extractor=llm_extractor, now=now,
            )
        except Exception:
            pass
    elif len(successes) >= 2 and all(s.get("success") for s in tool_summary):
        try:
            workflow = _build_workflow_note(reflection, tool_summary)
            profile = await profile_store.get(user_id)
            await _evolve_upsert_note(
                profile, workflow, store=profile_store, user_id=user_id,
                llm_extractor=llm_extractor, now=now,
            )
        except Exception:
            pass

    # 3. Failure → self-critique lesson (LLM)
    failures = [t for t in tool_summary if not t.get("success")]
    if failures:
        await _maybe_generate_lessons(agent, profile_store, user_id, failures)

    # 4. Bank config auto-update
    await _update_bank_config(agent, profile_store, user_id, tool_summary)

    # 5. Auto-settle learning from close_expense + user reply
    await _update_auto_settle(agent, profile_store, user_id, tool_summary)

    # 6. LLM-extracted semantic patterns → observed_patterns
    await _pipe_llm_patterns(agent, profile_store, user_id, tool_summary, final_response)


def _note_for_call(
    call: dict[str, Any],
    reflection: dict[str, Any],
    now: datetime,
) -> MemoryNote | None:
    """Build a single MemoryNote for a tool call. None if not interesting."""
    name = call.get("name", "")
    args = _args_safely(call)
    success = call.get("success", False)

    if not success:
        return _build_failure_note(call)

    if name not in _PROFILE_LEARN_TOOLS:
        return None

    # Multiple notes can come from a single call (payer + participants + category)
    # We pick the most informative: payer (person), category (category), or
    # single participant. The store's upsert_note handles each independently
    # if we return a list — but our contract is single note. Choose:
    paid_by = args.get("paid_by_name")
    category = args.get("category")
    participants = args.get("participant_names") or []

    if isinstance(paid_by, str) and paid_by:
        # payer note: higher importance, separate counter slot
        return MemoryNote(
            kind="person",
            name=str(paid_by).strip().lower(),
            content=f"Often pays for {category or 'expenses'}",
            importance=0.6,
            last_seen_at=now,
            embedding_hint=f"payer {paid_by} category {category}",
        )
    if isinstance(category, str) and category:
        return MemoryNote(
            kind="category",
            name=category.strip().lower(),
            content=f"User records {category} expenses",
            importance=0.5,
            last_seen_at=now,
            embedding_hint=f"category {category}",
        )
    if participants and isinstance(participants[0], str):
        return MemoryNote(
            kind="person",
            name=participants[0].strip().lower(),
            content=f"Often participates in {category or 'expenses'}",
            importance=0.4,
            last_seen_at=now,
            embedding_hint=f"participant {participants[0]} category {category}",
        )
    return None


async def _maybe_generate_lessons(
    agent: Any,
    store: Any,
    user_id: str,
    failures: list[dict[str, Any]],
) -> None:
    """Generate self-critique lessons from failures via LLMExtractor."""
    extractor = get_llm_extractor()
    if extractor is None or not hasattr(extractor, "generate_lesson"):
        return
    for f in failures[:3]:  # cap to avoid LLM spam
        try:
            lesson = await extractor.generate_lesson(
                tool=f.get("name", "unknown"),
                error_class=_classify_error(f.get("error_hint")),
                error_signature=(f.get("error_hint") or "")[:200],
                args_fingerprint=_fingerprint_args(_args_safely(f)),
            )
            if lesson:
                await store.add_lesson(user_id, lesson)
        except Exception:
            continue


async def _update_bank_config(
    agent: Any,
    store: Any,
    user_id: str,
    tool_summary: list[dict[str, Any]],
) -> None:
    """Patch last_used_bank_config_id on successful bank-config tools."""
    for call in tool_summary:
        if not call.get("success"):
            continue
        if call.get("name") not in _BANK_CONFIG_TOOLS:
            continue
        args = _args_safely(call)
        bc_id = args.get("bank_config_id") or args.get("bankConfigId")
        if not bc_id:
            continue
        try:
            uuid.UUID(str(bc_id))  # validate
            await store.patch(user_id, {"last_used_bank_config_id": bc_id})
            return  # one is enough
        except (ValueError, TypeError):
            continue


async def _update_auto_settle(
    agent: Any,
    store: Any,
    user_id: str,
    tool_summary: list[dict[str, Any]],
) -> None:
    """Update auto_settle_after_close based on user reply to close_expense offer.

    Heuristic (v1, LLM-free):
      - If close_expense succeeded AND latest user reply signal == "confirmed"
        → samples += 1, accepts += 1
      - If close_expense succeeded AND reply signal == "rejected"
        → samples += 1, accepts += 0
      - After 5+ samples: if accepts/samples < 0.2, flip auto_settle_after_close=False
    """
    had_close = any(
        c.get("success") and c.get("name") == "close_expense" for c in tool_summary
    )
    if not had_close:
        return
    try:
        profile = await store.get(user_id)
    except Exception:
        return
    samples = profile.auto_settle_samples
    accepts = profile.auto_settle_accepts

    # Detect reply signal from session_state
    state = getattr(agent, "session_state", {}) or {}
    reply_signal = state.get("latest_reply_signal")

    if reply_signal == "confirmed":
        samples += 1
        accepts += 1
    elif reply_signal == "rejected":
        samples += 1
    elif reply_signal == "unclear":
        # unclear doesn't count as a sample
        return
    else:
        # no signal known → don't update
        return

    updates: dict[str, Any] = {
        "auto_settle_samples": samples,
        "auto_settle_accepts": accepts,
    }
    if samples >= 5 and (accepts / samples) < 0.2:
        updates["auto_settle_after_close"] = False
    elif samples >= 5 and (accepts / samples) >= 0.5:
        updates["auto_settle_after_close"] = True
    try:
        await store.patch(user_id, updates)
    except Exception:
        pass


async def _pipe_llm_patterns(
    agent: Any,
    store: Any,
    user_id: str,
    tool_summary: list[dict[str, Any]],
    final_response: str,
) -> None:
    """Wire LLMExtractor output into observed_patterns (was dead)."""
    extractor = get_llm_extractor()
    if extractor is None:
        return
    try:
        intent = _user_intent(getattr(agent, "_last_messages", None) or [])
        if not intent:
            return
        unit = await extractor.extract_semantic(
            user_intent=intent,
            tools_called=tool_summary,
            final_response=final_response,
        )
        for pattern in (unit.preference_signals or []) + (unit.common_patterns or []):
            if pattern:
                await store.add_pattern(user_id, pattern[:200])
    except Exception:
        pass


# ---- Helpers ----

def _get_memory_manager(agent: Any) -> Any:
    ctx = getattr(agent, "context", None) or {}
    return ctx.get("memory_manager")


def _get_member_id(agent: Any) -> str:
    state = getattr(agent, "session_state", {}) or {}
    return str(state.get("member_id", ""))


def _get_tenant_id(agent: Any) -> str:
    state = getattr(agent, "session_state", {}) or {}
    return str(state.get("tenant_id", ""))


def _resolve_uuid(val: Any) -> uuid.UUID | str:
    if isinstance(val, uuid.UUID):
        return val
    try:
        return uuid.UUID(val)
    except (ValueError, TypeError):
        return str(val)


def _extract_final_response(run_output: Any) -> str:
    messages = getattr(run_output, "messages", None)
    if not messages:
        return ""
    for message in reversed(messages):
        if getattr(message, "role", None) == "assistant":
            content = getattr(message, "content", None)
            if content:
                return str(content).strip()
    return ""


def _get_user_id(agent: Any) -> str:
    """Get authenticated user_id from agent context or session_state."""
    ctx = getattr(agent, "context", None) or {}
    user_id = ctx.get("user_id")
    if user_id:
        return str(user_id)
    state = getattr(agent, "session_state", {}) or {}
    return str(state.get("user_id", ""))


def _get_profile_store(agent: Any) -> Any:
    """Get profile_store from agent context (Hermes USER.md analog)."""
    ctx = getattr(agent, "context", None) or {}
    return ctx.get("profile_store")
