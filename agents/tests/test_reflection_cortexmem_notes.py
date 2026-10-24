"""Tests for failure + workflow + ghost notes in _cortexmem_ingest.

The cortexmem extension lets the agent improve tool-call quality over time:
  - failed tool calls write MemoryNote(kind='failure')
  - successful multi-tool runs write MemoryNote(kind='workflow')
  - retry plan recoveries append a [ghost] string to observed_patterns

These tests exercise the helper functions in isolation. They are pure
(no Postgres, no Qdrant, no agent) — only `UserSkillProfile` mutation.
"""
from __future__ import annotations

import pytest

from cortexmem.profile_store import UserSkillProfile

from courtpay_agents.agent.execution.reflection import (
    _args_fingerprint,
    _record_failure_notes,
    _record_workflow_note,
    _record_ghost_pattern,
)


# ---- args fingerprint ----

def test_args_fingerprint_stable_across_reordering():
    a = {"x": 1, "y": [1, 2, 3]}
    b = {"y": [1, 2, 3], "x": 1}
    assert _args_fingerprint(a) == _args_fingerprint(b)


def test_args_fingerprint_handles_none_and_nested():
    a = {"k": None, "nested": {"a": 1, "b": None}}
    b = {"nested": {"b": None, "a": 1}, "k": None}
    assert _args_fingerprint(a) == _args_fingerprint(b)


def test_args_fingerprint_returns_16_chars():
    fp = _args_fingerprint({"hello": "world"})
    assert isinstance(fp, str)
    assert len(fp) == 16


# ---- failure notes ----

def test_failure_note_written_on_tool_error():
    profile = UserSkillProfile()
    _record_failure_notes(profile, [
        {
            "name": "create_expense",
            "args": {"total_amount": 0},
            "success": False,
            "error_class": "validation",
            "error_hint": "total_amount must be positive",
        },
    ])
    notes = profile.active_notes("failure")
    assert len(notes) == 1
    note = notes[0]
    assert note.error_class == "validation"
    assert note.decay_profile == "episodic"
    assert note.args_fingerprint == _args_fingerprint({"total_amount": 0})
    assert note.name == f"create_expense::{note.args_fingerprint}"


def test_failure_note_dedup_bumps_importance():
    profile = UserSkillProfile()
    summary = [
        {
            "name": "create_expense",
            "args": {"total_amount": 0},
            "success": False,
            "error_class": "validation",
            "error_hint": "bad",
        },
    ]
    _record_failure_notes(profile, summary)
    initial = profile.active_notes("failure")[0].importance
    _record_failure_notes(profile, summary)
    _record_failure_notes(profile, summary)
    notes = profile.active_notes("failure")
    assert len(notes) == 1
    assert notes[0].importance > initial
    assert notes[0].importance <= 1.0


def test_failure_note_ignores_success_calls():
    profile = UserSkillProfile()
    _record_failure_notes(profile, [
        {"name": "create_expense", "args": {}, "success": True, "error_hint": None},
    ])
    assert profile.active_notes("failure") == []


def test_failure_note_swallows_malformed_args_gracefully():
    """Best-effort contract: must not raise on malformed tool_summary."""
    profile = UserSkillProfile()
    bad = [{"name": None, "args": "not-a-dict", "success": False, "error_hint": "x"}]
    _record_failure_notes(profile, bad)  # should not raise
    # `args` is not a dict but _args_fingerprint coerces with repr(); the
    # note IS written (graceful coercion, not skip). The contract is
    # "must not raise", not "must skip".
    assert profile.active_notes("failure") == [] or \
        all(n.error_class == "unknown" for n in profile.active_notes("failure"))


# ---- workflow notes ----

def test_workflow_note_only_for_multi_tool_success():
    profile = UserSkillProfile()
    # Single success — no workflow.
    _record_workflow_note(profile, [
        {"name": "create_expense", "success": True, "args": {}},
    ])
    assert profile.active_notes("workflow") == []
    # Two successes — workflow written.
    _record_workflow_note(profile, [
        {"name": "create_expense", "success": True, "args": {}},
        {"name": "settle_all_debts", "success": True, "args": {}},
    ])
    wf = profile.active_notes("workflow")
    assert len(wf) == 1
    assert wf[0].workflow_steps == ["create_expense", "settle_all_debts"]
    assert wf[0].decay_profile == "procedural"


def test_workflow_success_count_bumps():
    profile = UserSkillProfile()
    summary = [
        {"name": "create_expense", "success": True, "args": {}},
        {"name": "settle_all_debts", "success": True, "args": {}},
    ]
    _record_workflow_note(profile, summary)
    _record_workflow_note(profile, summary)
    wf = profile.active_notes("workflow")
    assert wf[0].success_count == 2
    assert wf[0].importance > 0.5


def test_workflow_note_ignores_failures_in_sequence():
    """Workflow requires all steps to succeed; any failure breaks the sequence."""
    profile = UserSkillProfile()
    _record_workflow_note(profile, [
        {"name": "create_expense", "success": True, "args": {}},
        {"name": "settle_all_debts", "success": False, "args": {}, "error_hint": "x"},
    ])
    assert profile.active_notes("workflow") == []


# ---- ghost patterns ----

class _StubAgent:
    """Minimal agent with session_state for ghost pattern test."""

    def __init__(self, pending: dict | None) -> None:
        self.session_state = {"execution_state": {"pending_action": pending}}


@pytest.mark.asyncio
async def test_ghost_pattern_appended_on_retry_plan():
    profile = UserSkillProfile()
    agent = _StubAgent({
        "type": "retryable_tool_plan",
        "failed_call": {"name": "settle_all_debts"},
        "steps": [
            {"name": "settle_all_debts"},
            {"name": "confirm_settlement"},
        ],
    })
    await _record_ghost_pattern(profile, agent)
    assert profile.observed_patterns, "expected at least one pattern"
    assert profile.observed_patterns[0].startswith("[ghost] settle_all_debts")
    assert "confirm_settlement" in profile.observed_patterns[0]


@pytest.mark.asyncio
async def test_ghost_pattern_skipped_when_no_pending_action():
    profile = UserSkillProfile()
    agent = _StubAgent(None)
    await _record_ghost_pattern(profile, agent)
    assert profile.observed_patterns == []


@pytest.mark.asyncio
async def test_ghost_pattern_caps_at_10():
    profile = UserSkillProfile()
    profile.observed_patterns = [f"old-{i}" for i in range(9)]
    agent = _StubAgent({
        "type": "retryable_tool_plan",
        "failed_call": {"name": "x"},
        "steps": [{"name": "y"}],
    })
    await _record_ghost_pattern(profile, agent)
    assert len(profile.observed_patterns) == 10
    assert profile.observed_patterns[0].startswith("[ghost] x")


@pytest.mark.asyncio
async def test_ghost_pattern_falls_back_to_unknown_when_steps_missing():
    """No recovery steps set → pattern still recorded but recovery='unknown'."""
    profile = UserSkillProfile()
    agent = _StubAgent({
        "type": "retryable_tool_plan",
        "failed_call": {"name": "create_expense"},
    })
    await _record_ghost_pattern(profile, agent)
    assert profile.observed_patterns[0] == "[ghost] create_expense → unknown"


# ---- render integration ----

def test_failure_and_workflow_notes_appear_in_compact_prompt():
    profile = UserSkillProfile()
    _record_failure_notes(profile, [
        {"name": "create_expense", "args": {"total_amount": 0},
         "success": False, "error_class": "validation", "error_hint": "bad"},
    ])
    _record_workflow_note(profile, [
        {"name": "create_expense", "success": True, "args": {}},
        {"name": "settle_all_debts", "success": True, "args": {}},
    ])
    text = profile.to_compact_prompt()
    assert "Avoid these mistakes" in text
    # Render includes both name+fingerprint and error_class. Assert both parts.
    assert "create_expense::" in text
    assert "(validation)" in text
    assert "Workflows that usually work" in text
    assert "create_expense → settle_all_debts" in text
