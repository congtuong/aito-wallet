"""The cortexmem side-effect of a run (best-effort, fail-silent).

Opt-in via `agent.context["memory_manager"]`:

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
"""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone
from typing import Any, NamedTuple

from courtpay_agents.agent.execution.reflection_common import (
    _get_member_id,
    _get_tenant_id,
    _get_user_id,
)
from courtpay_agents.agent.execution.types import PendingActionType

# Keep the logger name of the module this code was split out of, so the
# log records are unchanged.
_log = logging.getLogger("courtpay_agents.agent.execution.reflection")


# ---- cortexmem ingest ----

def _cortexmem_context(agent: Any) -> dict[str, Any]:
    """The agent context dict used for the cortexmem ingest."""
    return getattr(agent, "context", None) or {}


def _cortexmem_identity(agent: Any, ctx: dict[str, Any]) -> tuple[str, str, str]:
    """(user_id, tenant_id, member_id) for the cortexmem ingest."""
    user_id = ctx.get("user_id") or _get_user_id(agent)
    tenant_id = ctx.get("tenant_id") or _get_tenant_id(agent)
    member_id = ctx.get("member_id") or _get_member_id(agent)
    return user_id, tenant_id, member_id


async def _cortexmem_ingest(
    agent: Any,
    tool_summary: list[dict[str, Any]],
    reflection: dict[str, Any],
) -> None:
    """Ingest run into cortexmem (Qdrant + UserSkillProfile blob)."""
    ctx = _cortexmem_context(agent)
    memory_manager = ctx.get("memory_manager")
    profile_store = ctx.get("profile_store")
    llm_extractor = ctx.get("llm_extractor")
    user_id, tenant_id, member_id = _cortexmem_identity(agent, ctx)
    if not user_id:
        return

    try:
        # a. Engram (semantic / episodic / procedural) — Qdrant
        await _ingest_engram(
            memory_manager=memory_manager,
            llm_extractor=llm_extractor,
            reflection=reflection,
            tool_summary=tool_summary,
            member_id=member_id,
            tenant_id=tenant_id,
        )

        # b. GhostMemory for failure → recovery (only if plan exists)
        await _ingest_ghost(
            memory_manager=memory_manager,
            agent=agent,
            reflection=reflection,
            member_id=member_id,
            tenant_id=tenant_id,
        )

        # c. Append learned_lesson to UserSkillProfile
        await _append_learned_lesson(
            profile_store=profile_store,
            reflection=reflection,
            user_id=user_id,
        )

        # d/e/f. Failure + workflow + ghost-pattern notes.
        await _record_profile_notes(
            profile_store=profile_store,
            user_id=user_id,
            tool_summary=tool_summary,
            agent=agent,
        )
    except Exception as exc:
        # cortexmem failure is non-fatal: log + continue
        _log.warning(
            "cortexmem ingest failed for user=%s: %r", user_id, exc, exc_info=True
        )


def _engram_run_data(
    reflection: dict[str, Any],
    tool_summary: list[dict[str, Any]],
) -> dict[str, Any]:
    """The payload handed to the engram ingest."""
    return {
        "user_intent": reflection.get("user_intent") or "",
        # EngramBuilder reads `tools_called`; under any other key the tool
        # sequence was silently dropped and every stored episode said "no
        # tools", which is also what "Similar past" showed the model.
        "tools_called": tool_summary,
        "final_response": reflection.get("final_response") or "",
        "success": reflection.get("success", True),
        "session_id": str(reflection.get("session_id") or ""),
    }


async def _ingest_engram(
    memory_manager: Any,
    llm_extractor: Any,
    reflection: dict[str, Any],
    tool_summary: list[dict[str, Any]],
    member_id: Any,
    tenant_id: Any,
) -> None:
    """a. Ingest the run as an engram (Qdrant: semantic/episodic/procedural)."""
    if memory_manager is None:
        return
    run_data = _engram_run_data(reflection, tool_summary)
    await memory_manager.ingest(
        run_data=run_data,
        member_id=str(member_id or ""),
        tenant_id=str(tenant_id or ""),
        llm_extract=(
            llm_extractor.extract_semantic if llm_extractor is not None else None
        ),
    )


def _ghost_scope(
    reflection: dict[str, Any],
    member_id: Any,
    tenant_id: Any,
) -> dict[str, str]:
    """Session/member/tenant identifiers used by the ghost-memory ingest."""
    return {
        "session_id": str(reflection.get("session_id") or ""),
        "member_id": str(member_id or ""),
        "tenant_id": str(tenant_id or ""),
    }


def _recovery_tool_entries(recovery_steps: list[Any]) -> list[dict[str, Any]]:
    """Map pending recovery steps to the ghost-memory recovery tool entries."""
    return [
        {"name": s.get("name"), "args": s.get("args", {})}
        for s in recovery_steps
        if isinstance(s, dict) and s.get("name")
    ]


def _pending_ghost_action(agent: Any) -> dict[str, Any] | None:
    """The pending retryable-tool-plan action, when present."""
    pending = (agent.session_state or {}).get("execution_state", {}).get(
        "pending_action"
    )
    if not pending or pending.get("type") != PendingActionType.RETRYABLE_TOOL_PLAN.value:
        return None
    return pending


def _ghost_failure_call(pending: dict[str, Any]) -> dict[str, Any] | None:
    """The failed tool call attached to a pending plan, when usable."""
    failure = pending.get("failed_call") or {}
    if not isinstance(failure, dict) or not failure.get("name"):
        return None
    return failure


def _ghost_recovery_steps(pending: dict[str, Any]) -> list[Any]:
    """Recovery steps of a pending plan (may be empty)."""
    return pending.get("steps") or []


async def _ingest_ghost(
    memory_manager: Any,
    agent: Any,
    reflection: dict[str, Any],
    member_id: Any,
    tenant_id: Any,
) -> None:
    """b. GhostMemory for failure → recovery (only if plan exists)."""
    if memory_manager is None:
        return
    pending = _pending_ghost_action(agent)
    if pending is None:
        return
    # Interceptor writes the failed tool under `failed_call`
    # (not `failure`); recovery steps live at top-level `pending.steps`
    # (set by the retry-plan generator, if any). Missing recovery
    # steps → skip ingest (don't write a misleading ghost).
    failure = _ghost_failure_call(pending)
    if failure is None:
        return
    recovery_steps = _ghost_recovery_steps(pending)
    if not recovery_steps:
        return
    scope = _ghost_scope(reflection, member_id, tenant_id)
    await memory_manager.ingest_ghost(
        session_id=scope["session_id"],
        member_id=scope["member_id"],
        tenant_id=scope["tenant_id"],
        failure_tool={
            "name": failure.get("name"),
            "args": failure.get("args", {}),
        },
        recovery_tools=_recovery_tool_entries(recovery_steps),
        ghost_type="retry",
    )


def _lesson_failure_detail(failures: list[Any]) -> tuple[str, str]:
    """(tool, reason) of the first recorded failure."""
    first = failures[0] if failures else None
    if not isinstance(first, dict):
        return "", ""
    tool = first.get("tool") or ""
    reason = (first.get("reason") or "")[:80]
    return tool, reason


def _lesson_head(reflection: dict[str, Any]) -> str:
    """The `[outcome] intent` head of a lesson (empty when no intent)."""
    outcome = "ok" if reflection.get("success") else "failed"
    intent = (reflection.get("user_intent") or "").strip()
    if not intent:
        return ""
    return f"[{outcome}] {intent[:160]}"


def _build_lesson(reflection: dict[str, Any]) -> str:
    """Build the `learned_lesson` line for a reflection (empty when no intent)."""
    lesson = _lesson_head(reflection)
    if not lesson:
        return ""
    failures = reflection.get("failures") or []
    if failures:
        tool, reason = _lesson_failure_detail(failures)
        if tool:
            lesson += f" | {tool}: {reason}"
    return lesson


async def _append_learned_lesson(
    profile_store: Any,
    reflection: dict[str, Any],
    user_id: str,
) -> None:
    """c. Append learned_lesson to UserSkillProfile."""
    if profile_store is None:
        return
    lesson = _build_lesson(reflection)
    if not lesson:
        return
    add_lesson = getattr(profile_store, "add_lesson", None)
    if callable(add_lesson):
        await add_lesson(str(user_id), lesson)


async def _record_profile_notes(
    profile_store: Any,
    user_id: str,
    tool_summary: list[dict[str, Any]],
    agent: Any,
) -> None:
    """d/e/f. Failure + workflow + ghost-pattern notes — batched single save.

    Single profile read at top, in-memory mutation, single save at bottom.
    Avoids N+1 Postgres round-trips when many tool calls fail.
    """
    if profile_store is None:
        return
    try:
        profile = await profile_store.get(str(user_id))
    except Exception as exc:
        _log.warning("cortexmem profile read failed for user=%s: %s", user_id, exc)
        profile = None
    if profile is None:
        return
    _record_failure_notes(profile, tool_summary)
    _record_workflow_note(profile, tool_summary)
    await _record_ghost_pattern(profile, agent)
    try:
        await profile_store.save(str(user_id), profile)
    except Exception as exc:
        _log.warning(
            "cortexmem profile save failed for user=%s: %s", user_id, exc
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


class _FailureNoteFields(NamedTuple):
    """Normalized fields of a single failed tool call."""

    name: str
    fingerprint: str
    note_name: str
    error_class: str
    error_hint: str


def _failure_note_fields(call: dict[str, Any]) -> _FailureNoteFields:
    """Normalize one failed tool call into the fields of a failure note."""
    name = call.get("name") or "unknown"
    args = call.get("args") or {}
    fingerprint = _args_fingerprint(args)
    error_class = call.get("error_class") or "unknown"
    error_hint = (call.get("error_hint") or "")[:200]
    return _FailureNoteFields(
        name=name,
        fingerprint=fingerprint,
        note_name=f"{name}::{fingerprint}",
        error_class=error_class,
        error_hint=error_hint,
    )


def _active_failure_notes(profile: Any) -> dict[str, Any]:
    """Active `failure` notes of the profile, keyed by note name."""
    return {n.name: n for n in profile.notes
            if n.kind == "failure" and n.is_active()}


def _new_failure_note(memory_note_cls: Any, fields: _FailureNoteFields) -> Any:
    """Build the `MemoryNote(kind='failure')` for one failed tool call."""
    return memory_note_cls(
        kind="failure",
        name=fields.note_name,
        content=f"{fields.name} failed: {(fields.error_hint or '')[:160]}",
        tags=[fields.name, fields.error_class],
        error_class=fields.error_class,
        error_signature=fields.error_hint,
        args_fingerprint=fields.fingerprint,
        decay_profile="episodic",
        importance=0.6,
    )


def _record_one_failure_note(
    profile: Any,
    call: dict[str, Any],
    active_failures: dict[str, Any],
    now: Any,
    memory_note_cls: Any,
) -> None:
    """Record (or bump) the failure note of one failed tool call."""
    if call.get("success"):
        return
    fields = _failure_note_fields(call)

    existing = active_failures.get(fields.note_name)
    if existing is not None:
        existing.last_seen_at = now
        existing.importance = min(1.0, existing.importance + 0.05)
        return
    note = _new_failure_note(memory_note_cls, fields)
    profile.notes.append(note)
    active_failures[fields.note_name] = note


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
    from cortexmem import MemoryNote

    now = datetime.now(timezone.utc)
    active_failures = _active_failure_notes(profile)
    for call in tool_summary or []:
        try:
            _record_one_failure_note(
                profile, call, active_failures, now, MemoryNote
            )
        except Exception as exc:
            _log.warning("failure note skipped: %s", exc)
            continue


def _successful_tool_sequence(
    tool_summary: list[dict[str, Any]] | None,
) -> list[str]:
    """Ordered names of the successful tool calls in a run."""
    return [
        t.get("name")
        for t in (tool_summary or [])
        if t.get("success") and t.get("name")
    ]


def _find_active_workflow_note(profile: Any, fingerprint: str) -> Any:
    """The active workflow note with this fingerprint, if any."""
    return next(
        (n for n in profile.notes
         if n.kind == "workflow" and n.name == fingerprint and n.is_active()),
        None,
    )


def _record_workflow_note(profile: Any, tool_summary: list[dict[str, Any]] | None) -> None:
    """Write `MemoryNote(kind='workflow')` for successful multi-tool sequences.

    Sequence = ordered list of successful tool names. ≥ 2 successes required
    (single tool runs don't carry workflow signal). Dedup by `name =
    'tool1::tool2::...'`. Repeat → bump `success_count` + `importance`.
    `decay_profile='procedural'` keeps wisdom for ~693 days.
    """
    from cortexmem import MemoryNote

    successful = _successful_tool_sequence(tool_summary)
    if len(successful) < 2:
        return

    fingerprint = "::".join(successful)
    now = datetime.now(timezone.utc)
    try:
        existing = _find_active_workflow_note(profile, fingerprint)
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


def _pending_retry_action(agent: Any) -> dict[str, Any] | None:
    """The pending retryable-tool-plan action on the agent, if any."""
    state = getattr(agent, "session_state", {}) or {}
    pending = (state.get("execution_state") or {}).get("pending_action")
    if not pending or pending.get("type") != PendingActionType.RETRYABLE_TOOL_PLAN.value:
        return None
    return pending


def _pending_recovery_steps(pending: dict[str, Any]) -> list[Any]:
    """The recovery steps of a pending plan.

    Recovery steps live at top-level `pending.steps` (set by retry-plan
    generator). Fall back to payload.steps for legacy plans.
    """
    return pending.get("steps") or (pending.get("payload") or {}).get("steps") or []


def _recovery_tool_names(pending: dict[str, Any]) -> list[str]:
    """Names of the recovery steps attached to a pending retryable plan."""
    steps = _pending_recovery_steps(pending)
    return [
        s.get("name") for s in steps if isinstance(s, dict) and s.get("name")
    ]


def _ghost_pattern_text(pending: dict[str, Any]) -> str | None:
    """The `[ghost] failure → recovery` pattern text for a pending plan."""
    failure = pending.get("failed_call") or {}
    failure_name = failure.get("name")
    if not failure_name:
        return None
    recovery = " → ".join(_recovery_tool_names(pending)) or "unknown"
    return f"[ghost] {failure_name} → {recovery}"[:200]


async def _record_ghost_pattern(profile: Any, agent: Any) -> None:
    """Append `[ghost] failure → recovery` to `observed_patterns`.

    Only fires when `execution_state.pending_action.type ==
    RETRYABLE_TOOL_PLAN`. Pattern is capped at 10 (matches FileUserProfileStore
    convention). Dedup via string match so repeated retries of the same
    failure→recovery don't accumulate duplicates.
    """
    pending = _pending_retry_action(agent)
    if pending is None:
        return
    pattern = _ghost_pattern_text(pending)
    if pattern is None:
        return

    existing = list(getattr(profile, "observed_patterns", []) or [])
    if pattern in existing:
        return
    profile.observed_patterns = [pattern, *existing][:10]
