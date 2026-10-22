"""Post-run reflection — slim + cortexmem side-effect.

Three responsibilities:

  1. Append a structured reflection record to `agent.session_state
     ["execution_state"]["reflections"]` — consumed by the front-end
     execution-state UI and the retry loop.
  2. Patch two domain-specific scalars on the `user_skill_profiles` table:
     `last_used_bank_config_id` on bank-tool success, and the
     `auto_settle_*` accept/reject counters on close_expense reply.
  3. Persist a trace via `TraceLogger` for ops + post-mortem analysis.
  4. cortexmem side-effect (best-effort, fail-silent):
       a. Ingest the run as an engram (Qdrant: semantic/episodic/procedural).
       b. On tool failure with a recovery plan in session_state, record a
          GhostMemory (failure → recovery pattern).
       c. Append a `learned_lesson` note to UserSkillProfile.blob.
       d. Write `MemoryNote(kind="failure")` per failed tool call (episodic,
          dedup by `tool::args_fingerprint`; bumps importance on repeat).
       e. Write `MemoryNote(kind="workflow")` for multi-tool success sequences
          (procedural, bumps `success_count` on repeat).
       f. Append `[ghost] failure → recovery` to `observed_patterns` so the
          retry strategy rides into the prompt without a Qdrant round-trip.

Reflection always runs (so reflection-record + trace + prefs are guaranteed).
cortexmem layer is opt-in via `agent.context["memory_manager"]` and never
breaks the run.
"""
from __future__ import annotations

import hashlib
import json
import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from app.agent.execution.types import PendingActionType
from app.agent.preferences.store import get_prefs, patch_prefs
from app.agent.evolution.tracer import TraceLogger
from app.database import async_session_maker

_log = logging.getLogger(__name__)


# ---- Tool-call summary helpers (unchanged shape — front-end consumes the dict) ----

_ERROR_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("validation", ("validation", "must be", "phải là", "không hợp lệ", "invalid", "missing", "thiếu")),
    ("not_found", ("not found", "không tìm thấy", "does not exist", "404")),
    ("auth", ("forbidden", "unauthorized", "không có quyền", "401", "403", "permission")),
    ("conflict", ("already exists", "đã tồn tại", "duplicate", "conflict", "409")),
]


def _classify_error(hint: str | None) -> str:
    if not hint:
        return "unknown"
    h = hint.lower()
    for cls, patterns in _ERROR_PATTERNS:
        for p in patterns:
            if p in h:
                return cls
    return "unknown"


def _args_safely(call: dict[str, Any]) -> dict[str, Any]:
    args = call.get("args")
    return args if isinstance(args, dict) else {}


def _user_intent(messages: list[Any] | None) -> str:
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
    summary: list[dict[str, Any]] = []
    for tool in tools or []:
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
    if not session_state:
        return 0
    pending = session_state.get("execution_state", {}).get("pending_action")
    if pending and pending.get("type") == PendingActionType.RETRYABLE_TOOL_PLAN.value:
        return pending.get("attempts", 0)
    return 0


def _build_reflection_record(
    run_output: Any,
    tool_summary: list[dict[str, Any]],
    recovery_attempts: int,
) -> dict[str, Any]:
    failures = [t for t in tool_summary if not t["success"]]
    return {
        "run_id": getattr(run_output, "run_id", None),
        "session_id": getattr(run_output, "session_id", None),
        "user_intent": _user_intent(getattr(run_output, "messages", None)),
        "tools_called": tool_summary,
        "success": len(failures) == 0,
        "failures": [
            {"tool": f["name"], "reason": f["error_hint"]} for f in failures
        ],
        "recovery_attempts": recovery_attempts,
        "skill_suggestion": None,
        "created_at": None,
    }


# ---- Scalar patches ----

# Tools whose args carry a `bank_config_id` (or camelCase variant). On success
# we remember the last one the user picked so the next run can offer it as a
# default.
_BANK_CONFIG_TOOLS: frozenset[str] = frozenset({
    "generate_bank_transfer_qr",
    "settle_all_debts",
    "confirm_settlement",
    "send_bank_qr",
})


async def _patch_bank_config(tool_summary: list[dict[str, Any]], user_id: str) -> None:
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
        except (ValueError, TypeError):
            continue
        await patch_prefs(user_id, {"last_used_bank_config_id": str(bc_id)})
        return  # one is enough


async def _patch_auto_settle(
    tool_summary: list[dict[str, Any]],
    user_id: str,
    latest_reply_signal: str | None,
) -> None:
    """Update auto_settle_after_close based on the user's reply to close_expense.

    Heuristic (v1, LLM-free):
      - close_expense succeeded AND reply == "confirmed" → samples += 1, accepts += 1
      - close_expense succeeded AND reply == "rejected" → samples += 1, accepts += 0
      - After 5+ samples: flip auto_settle_after_close off if accept rate < 0.2,
        flip on if accept rate >= 0.5.
    """
    had_close = any(
        c.get("success") and c.get("name") == "close_expense" for c in tool_summary
    )
    if not had_close:
        return
    if latest_reply_signal not in {"confirmed", "rejected"}:
        return

    current = await get_prefs(user_id)
    samples = int(current.get("auto_settle_samples") or 0) + 1
    accepts = int(current.get("auto_settle_accepts") or 0) + (
        1 if latest_reply_signal == "confirmed" else 0
    )
    updates: dict[str, Any] = {
        "auto_settle_samples": samples,
        "auto_settle_accepts": accepts,
    }
    if samples >= 5:
        rate = accepts / samples
        if rate < 0.2:
            updates["auto_settle_after_close"] = False
        elif rate >= 0.5:
            updates["auto_settle_after_close"] = True
    await patch_prefs(user_id, updates)


async def _patch_prefs(agent: Any, tool_summary: list[dict[str, Any]]) -> None:
    """Patch user_skill_profiles scalars from the run.

    Best-effort: any failure is swallowed because this hook must never break
    the agent run.
    """
    user_id = _get_user_id(agent)
    if not user_id:
        return
    try:
        await _patch_bank_config(tool_summary, user_id)
        state = getattr(agent, "session_state", {}) or {}
        reply_signal = state.get("latest_reply_signal")
        await _patch_auto_settle(tool_summary, user_id, reply_signal)
    except Exception:
        # Never raise from a profile write.
        pass


# ---- Trace log ----

async def _trace_log(
    agent: Any,
    session: Any,
    reflection: dict[str, Any],
    final_response: str,
) -> None:
    tid = _resolve_uuid(_get_tenant_id(agent))
    mid = _resolve_uuid(_get_member_id(agent))
    tracer = TraceLogger()
    try:
        if session is not None:
            await tracer.log(
                session,
                tenant_id=tid,
                member_id=mid,
                session_id=str(reflection.get("session_id") or ""),
                user_intent=reflection.get("user_intent"),
                tools_called=reflection.get("tools_called"),
                final_response=final_response,
                success=reflection.get("success"),
                reflection=reflection,
            )
            return
        async with async_session_maker() as db_session:
            await tracer.log(
                db_session,
                tenant_id=tid,
                member_id=mid,
                session_id=str(reflection.get("session_id") or ""),
                user_intent=reflection.get("user_intent"),
                tools_called=reflection.get("tools_called"),
                final_response=final_response,
                success=reflection.get("success"),
                reflection=reflection,
            )
    except Exception:
        pass


# ---- Main entry point ----

async def reflect_on_run(
    run_output: Any,
    agent: Any = None,
    session: Any = None,
    **kwargs: Any,
) -> Any:
    """Post-hook: append reflection, patch prefs, write trace, ingest cortexmem.

    The work runs in the background: writing the profile and ingesting
    the memory costs an embedding call and an extraction call, and the
    user is waiting for the answer, not for the bookkeeping.
    """
    if agent is None:
        return None
    try:
        task = asyncio.get_running_loop().create_task(
            _reflect_in_background(run_output, agent, session)
        )
    except RuntimeError:  # no running loop (tests)
        await _reflect_in_background(run_output, agent, session)
        return None
    return task


async def _reflect_in_background(
    run_output: Any,
    agent: Any,
    session: Any,
) -> None:
    """The reflection itself. Failures are logged, never raised."""
    try:
        await _reflect(run_output, agent, session)
    except Exception as exc:  # noqa: BLE001
        logger.warning("reflection failed: %s", exc)


async def _reflect(
    run_output: Any,
    agent: Any,
    session: Any,
) -> None:
    """Append the reflection, patch the prefs, write the trace, ingest memory."""
    if not hasattr(agent, "session_state") or agent.session_state is None:
        agent.session_state = {}

    tool_summary = _summarize_tool_calls(getattr(run_output, "tools", None))
    recovery_attempts = _count_recovery_attempts(getattr(run_output, "session_state", None))
    reflection = _build_reflection_record(run_output, tool_summary, recovery_attempts)
    final_response = _extract_final_response(run_output)
    reflection["final_response"] = final_response

    # 1. Append to execution_state.reflections (consumed by front-end + retry loop).
    execution_state = agent.session_state.setdefault("execution_state", {})
    execution_state.setdefault("reflections", []).append(reflection)

    # 2. Patch domain-specific scalars on user_skill_profiles.
    await _patch_prefs(agent, tool_summary)

    # 3. Persist trace.
    await _trace_log(agent, session, reflection, final_response)

    # 4. cortexmem side-effect (best-effort, fail-silent).
    await _cortexmem_ingest(agent, tool_summary, reflection)


# ---- cortexmem ingest ----

async def _cortexmem_ingest(
    agent: Any,
    tool_summary: list[dict[str, Any]],
    reflection: dict[str, Any],
) -> None:
    """Ingest run into cortexmem (Qdrant + UserSkillProfile blob)."""
    ctx = getattr(agent, "context", None) or {}
    memory_manager = ctx.get("memory_manager")
    profile_store = ctx.get("profile_store")
    llm_extractor = ctx.get("llm_extractor")
    user_id = ctx.get("user_id") or _get_user_id(agent)
    tenant_id = ctx.get("tenant_id") or _get_tenant_id(agent)
    member_id = ctx.get("member_id") or _get_member_id(agent)
    if not user_id:
        return

    try:
        # a. Engram (semantic / episodic / procedural) — Qdrant
        if memory_manager is not None:
            run_data: dict[str, Any] = {
                "user_intent": reflection.get("user_intent") or "",
                "tool_calls": tool_summary,
                "final_response": reflection.get("final_response") or "",
                "success": reflection.get("success", True),
                "session_id": str(reflection.get("session_id") or ""),
            }
            await memory_manager.ingest(
                run_data=run_data,
                member_id=str(member_id or ""),
                tenant_id=str(tenant_id or ""),
                llm_extract=(
                    llm_extractor.extract_semantic if llm_extractor is not None else None
                ),
            )

        # b. GhostMemory for failure → recovery (only if plan exists)
        if memory_manager is not None:
            pending = (agent.session_state or {}).get("execution_state", {}).get(
                "pending_action"
            )
            if pending and pending.get("type") == PendingActionType.RETRYABLE_TOOL_PLAN.value:
                # Interceptor writes the failed tool under `failed_call`
                # (not `failure`); recovery steps live at top-level `pending.steps`
                # (set by the retry-plan generator, if any). Missing recovery
                # steps → skip ingest (don't write a misleading ghost).
                failure = pending.get("failed_call") or {}
                if isinstance(failure, dict) and failure.get("name"):
                    recovery_steps = pending.get("steps") or []
                    if recovery_steps:
                        await memory_manager.ingest_ghost(
                            session_id=str(reflection.get("session_id") or ""),
                            member_id=str(member_id or ""),
                            tenant_id=str(tenant_id or ""),
                            failure_tool={
                                "name": failure.get("name"),
                                "args": failure.get("args", {}),
                            },
                            recovery_tools=[
                                {"name": s.get("name"), "args": s.get("args", {})}
                                for s in recovery_steps
                                if isinstance(s, dict) and s.get("name")
                            ],
                            ghost_type="retry",
                        )

        # c. Append learned_lesson to UserSkillProfile
        if profile_store is not None:
            outcome = "ok" if reflection.get("success") else "failed"
            intent = (reflection.get("user_intent") or "").strip()
            failures = reflection.get("failures") or []
            if intent:
                lesson = f"[{outcome}] {intent[:160]}"
                if failures:
                    first = failures[0]
                    if isinstance(first, dict):
                        tool = first.get("tool") or ""
                        reason = (first.get("reason") or "")[:80]
                        if tool:
                            lesson += f" | {tool}: {reason}"
                add_lesson = getattr(profile_store, "add_lesson", None)
                if callable(add_lesson):
                    await add_lesson(str(user_id), lesson)

        # d/e/f. Failure + workflow + ghost-pattern notes — batched single save.
        # Single profile read at top, in-memory mutation, single save at bottom.
        # Avoids N+1 Postgres round-trips when many tool calls fail.
        if profile_store is not None:
            try:
                profile = await profile_store.get(str(user_id))
            except Exception as exc:
                _log.warning("cortexmem profile read failed for user=%s: %s", user_id, exc)
                profile = None
            if profile is not None:
                _record_failure_notes(profile, tool_summary)
                _record_workflow_note(profile, tool_summary)
                await _record_ghost_pattern(profile, agent)
                try:
                    await profile_store.save(str(user_id), profile)
                except Exception as exc:
                    _log.warning(
                        "cortexmem profile save failed for user=%s: %s", user_id, exc
                    )
    except Exception as exc:
        # cortexmem failure is non-fatal: log + continue
        _log.warning(
            "cortexmem ingest failed for user=%s: %r", user_id, exc, exc_info=True
        )


# ---- cortexmem failure / workflow / ghost-pattern helpers ----

def _args_fingerprint(args: Any) -> str:
    """Stable 16-char hash for tool-args dedup across reordering.

    `args` may be a dict, None, or anything (best-effort). Non-dict inputs are
    coerced via `repr()` so the function never raises.
    """
    if not isinstance(args, dict):
        canon = repr(args)
    else:
        canon = json.dumps(args, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha1(canon.encode("utf-8")).hexdigest()[:16]


def _record_failure_notes(profile: Any, tool_summary: list[dict[str, Any]] | None) -> None:
    """Write one `MemoryNote(kind='failure')` per failed tool call.

    Dedup via `name = "{tool}::{args_fingerprint}"`. Existing active note →
    bump `importance` + `last_seen_at`. New note → `decay_profile='episodic'`
    so one-off failures fade in ~7 days while recurring failures climb.

    Best-effort: malformed entries are skipped, never raise. Walks the notes
    list directly (not `get_note`) because `note_index` is rebuilt only at
    `save()` time — calling `get_note` on a freshly-loaded profile would
    miss existing active notes.
    """
    from cortexmem.profile_store import MemoryNote

    now = datetime.now(timezone.utc)
    active_failures = {n.name: n for n in profile.notes
                       if n.kind == "failure" and n.is_active()}
    for call in tool_summary or []:
        try:
            if call.get("success"):
                continue
            name = call.get("name") or "unknown"
            args = call.get("args") or {}
            fingerprint = _args_fingerprint(args)
            note_name = f"{name}::{fingerprint}"
            error_class = call.get("error_class") or "unknown"
            error_hint = (call.get("error_hint") or "")[:200]

            existing = active_failures.get(note_name)
            if existing is not None:
                existing.last_seen_at = now
                existing.importance = min(1.0, existing.importance + 0.05)
                continue
            note = MemoryNote(
                kind="failure",
                name=note_name,
                content=f"{name} failed: {(error_hint or '')[:160]}",
                tags=[name, error_class],
                error_class=error_class,
                error_signature=error_hint,
                args_fingerprint=fingerprint,
                decay_profile="episodic",
                importance=0.6,
            )
            profile.notes.append(note)
            active_failures[note_name] = note
        except Exception as exc:
            _log.warning("failure note skipped: %s", exc)
            continue


def _record_workflow_note(profile: Any, tool_summary: list[dict[str, Any]] | None) -> None:
    """Write `MemoryNote(kind='workflow')` for successful multi-tool sequences.

    Sequence = ordered list of successful tool names. ≥ 2 successes required
    (single tool runs don't carry workflow signal). Dedup by `name =
    'tool1::tool2::...'`. Repeat → bump `success_count` + `importance`.
    `decay_profile='procedural'` keeps wisdom for ~693 days.
    """
    from cortexmem.profile_store import MemoryNote

    successful = [
        t.get("name")
        for t in (tool_summary or [])
        if t.get("success") and t.get("name")
    ]
    if len(successful) < 2:
        return

    fingerprint = "::".join(successful)
    now = datetime.now(timezone.utc)
    try:
        existing = next(
            (n for n in profile.notes
             if n.kind == "workflow" and n.name == fingerprint and n.is_active()),
            None,
        )
        if existing is not None:
            existing.success_count += 1
            existing.importance = min(1.0, existing.importance + 0.05)
            existing.last_seen_at = now
            return
        profile.notes.append(MemoryNote(
            kind="workflow",
            name=fingerprint,
            content=f"Proven sequence: {' → '.join(successful)}",
            tags=list(successful),
            workflow_steps=successful,
            success_count=1,
            decay_profile="procedural",
            importance=0.5,
        ))
    except Exception as exc:
        _log.warning("workflow note skipped: %s", exc)


async def _record_ghost_pattern(profile: Any, agent: Any) -> None:
    """Append `[ghost] failure → recovery` to `observed_patterns`.

    Only fires when `execution_state.pending_action.type ==
    RETRYABLE_TOOL_PLAN`. Pattern is capped at 10 (matches FileUserProfileStore
    convention). Dedup via string match so repeated retries of the same
    failure→recovery don't accumulate duplicates.
    """
    state = getattr(agent, "session_state", {}) or {}
    pending = (state.get("execution_state") or {}).get("pending_action")
    if not pending or pending.get("type") != PendingActionType.RETRYABLE_TOOL_PLAN.value:
        return
    failure = pending.get("failed_call") or {}
    failure_name = failure.get("name")
    if not failure_name:
        return
    # Recovery steps live at top-level `pending.steps` (set by retry-plan
    # generator). Fall back to payload.steps for legacy plans.
    steps = pending.get("steps") or (pending.get("payload") or {}).get("steps") or []
    recovery_names = [
        s.get("name") for s in steps if isinstance(s, dict) and s.get("name")
    ]
    recovery = " → ".join(recovery_names) or "unknown"
    pattern = f"[ghost] {failure_name} → {recovery}"[:200]

    existing = list(getattr(profile, "observed_patterns", []) or [])
    if pattern in existing:
        return
    profile.observed_patterns = [pattern, *existing][:10]


# ---- Helpers (used by tests + legacy callers) ----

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
    """Get authenticated user_id from agent context or session_state.

    Returns "" if no real user_id is present (e.g. mocked agent in tests).
    """
    ctx = getattr(agent, "context", None) or {}
    user_id = ctx.get("user_id")
    if isinstance(user_id, str) and user_id:
        return user_id
    state = getattr(agent, "session_state", {}) or {}
    raw = state.get("user_id", "")
    return raw if isinstance(raw, str) else ""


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
