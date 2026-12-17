"""Scalar patches on the user profile after a run.

Two domain-specific scalars on the `user_skill_profiles` table:
`last_used_bank_config_id` on bank-tool success, and the `auto_settle_*`
accept/reject counters on close_expense reply.
"""
from __future__ import annotations

import uuid
from typing import Any

from courtpay_agents.agent.execution.reflection_common import _args_safely, _get_user_id
from courtpay_agents.agent.preferences.store import get_prefs, patch_prefs


# ---- Scalar patches ----

# Tools whose args carry a `bank_config_id` (or camelCase variant). On success
# we remember the last one the user picked so the next run can offer it as a
# default.
_BANK_CONFIG_TOOLS: frozenset[str] = frozenset({
    "generate_bank_transfer_qr",
    "settle_all_debts",
    "settle_all_debts_from_debtor",
    "confirm_settlement",
})


def _bank_config_id_of(call: dict[str, Any]) -> str | None:
    """The validated bank_config_id carried by a tool call's args."""
    args = _args_safely(call)
    bc_id = args.get("bank_config_id") or args.get("bankConfigId")
    if not bc_id:
        return None
    try:
        uuid.UUID(str(bc_id))  # validate
    except (ValueError, TypeError):
        return None
    return str(bc_id)


async def _patch_bank_config(tool_summary: list[dict[str, Any]], user_id: str) -> None:
    for call in tool_summary:
        if not call.get("success"):
            continue
        if call.get("name") not in _BANK_CONFIG_TOOLS:
            continue
        bc_id = _bank_config_id_of(call)
        if bc_id is None:
            continue
        await patch_prefs(user_id, {"last_used_bank_config_id": bc_id})
        return  # one is enough


def _had_close_expense(tool_summary: list[dict[str, Any]]) -> bool:
    """True when a `close_expense` call succeeded in this run."""
    return any(
        c.get("success") and c.get("name") == "close_expense" for c in tool_summary
    )


def _auto_settle_threshold_update(samples: int, accepts: int) -> bool | None:
    """The `auto_settle_after_close` value implied by the accept rate.

    None → leave the flag untouched (not enough samples, or an ambiguous rate).
    """
    if samples < 5:
        return None
    rate = accepts / samples
    if rate < 0.2:
        return False
    if rate >= 0.5:
        return True
    return None


def _auto_settle_counters(
    current: dict[str, Any],
    latest_reply_signal: str,
) -> tuple[int, int]:
    """The updated (samples, accepts) counters after this reply."""
    samples = int(current.get("auto_settle_samples") or 0) + 1
    accepts = int(current.get("auto_settle_accepts") or 0) + (
        1 if latest_reply_signal == "confirmed" else 0
    )
    return samples, accepts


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
    if not _had_close_expense(tool_summary):
        return
    if latest_reply_signal not in {"confirmed", "rejected"}:
        return

    current = await get_prefs(user_id)
    samples, accepts = _auto_settle_counters(current, latest_reply_signal)
    updates: dict[str, Any] = {
        "auto_settle_samples": samples,
        "auto_settle_accepts": accepts,
    }
    threshold = _auto_settle_threshold_update(samples, accepts)
    if threshold is not None:
        updates["auto_settle_after_close"] = threshold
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
