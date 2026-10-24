"""The trace record of a run, persisted for ops + post-mortem analysis."""
from __future__ import annotations

from typing import Any

from courtpay_agents.agent.evolution.tracer import TraceLogger
from courtpay_agents.agent.execution.reflection_common import (
    _get_member_id,
    _get_tenant_id,
    _resolve_uuid,
)
from courtpay_agents.database import async_session_maker


# ---- Trace log ----

async def _write_trace(
    tracer: TraceLogger,
    target: Any,
    tid: Any,
    mid: Any,
    reflection: dict[str, Any],
    final_response: str,
) -> None:
    """Persist one trace record."""
    await tracer.log(
        target,
        tenant_id=tid,
        member_id=mid,
        session_id=str(reflection.get("session_id") or ""),
        user_intent=reflection.get("user_intent"),
        tools_called=reflection.get("tools_called"),
        final_response=final_response,
        success=reflection.get("success"),
        reflection=reflection,
    )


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
            await _write_trace(
                tracer, session, tid, mid, reflection, final_response
            )
            return
        async with async_session_maker() as db_session:
            await _write_trace(
                tracer, db_session, tid, mid, reflection, final_response
            )
    except Exception:
        pass
