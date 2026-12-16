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

The implementation is split by concern:

- ``reflection_summary`` — the tool-call summary and the reflection record
- ``reflection_prefs`` — the two user-profile scalar patches
- ``reflection_trace`` — the trace record persisted for ops
- ``reflection_memory`` — the cortexmem ingest and its profile notes
- ``reflection_common`` — the low-level helpers those modules share

This module is the façade the rest of the service imports: it wires the
post-hook and re-exports every name the modules below define, so
``from courtpay_agents.agent.execution.reflection import reflect_on_run``
keeps working.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from courtpay_agents.database import async_session_maker

from courtpay_agents.agent.execution.reflection_common import (  # noqa: F401
    _args_safely,
    _context_user_id,
    _get_member_id,
    _get_tenant_id,
    _get_user_id,
    _resolve_uuid,
)
from courtpay_agents.agent.execution.reflection_memory import (  # noqa: F401
    _FailureNoteFields,
    _active_failure_notes,
    _append_learned_lesson,
    _args_fingerprint,
    _build_lesson,
    _cortexmem_context,
    _cortexmem_identity,
    _cortexmem_ingest,
    _engram_run_data,
    _failure_note_fields,
    _find_active_workflow_note,
    _ghost_failure_call,
    _ghost_pattern_text,
    _ghost_recovery_steps,
    _ghost_scope,
    _ingest_engram,
    _ingest_ghost,
    _lesson_failure_detail,
    _lesson_head,
    _new_failure_note,
    _pending_ghost_action,
    _pending_recovery_steps,
    _pending_retry_action,
    _recovery_tool_entries,
    _recovery_tool_names,
    _record_failure_notes,
    _record_ghost_pattern,
    _record_one_failure_note,
    _record_profile_notes,
    _record_workflow_note,
    _successful_tool_sequence,
)
from courtpay_agents.agent.execution.reflection_prefs import (  # noqa: F401
    _BANK_CONFIG_TOOLS,
    _auto_settle_counters,
    _auto_settle_threshold_update,
    _bank_config_id_of,
    _had_close_expense,
    _patch_auto_settle,
    _patch_bank_config,
    _patch_prefs,
)
from courtpay_agents.agent.execution.reflection_summary import (  # noqa: F401
    _build_reflection_record,
    _count_recovery_attempts,
    _error_hint_from_payload,
    _extract_error_hint,
    _extract_final_response,
    _extract_user_intent,
    _is_tool_success,
    _summarize_tool_calls,
    _tool_call_succeeded,
    _tool_display_args,
    _tool_display_name,
    _user_intent,
)
from courtpay_agents.agent.execution.reflection_trace import (  # noqa: F401
    _trace_log,
    _write_trace,
)

_log = logging.getLogger(__name__)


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
        _log.warning("reflection failed: %s", exc)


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

    # 5. Tool-call KB: a separate table of successful call shapes, independent
    # of cortexmem (it works without an embedding key). Best-effort.
    try:
        from courtpay_agents.agent.tool_call_kb import record_tool_calls

        await record_tool_calls(
            tool_summary,
            reflection.get("user_intent") or "",
            async_session_maker,
            tenant_id=_get_tenant_id(agent),
        )
    except Exception as exc:
        _log.warning("tool-call KB hook failed: %s", exc)
