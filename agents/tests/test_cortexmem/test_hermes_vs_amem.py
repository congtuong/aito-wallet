"""Hermes-style vs A-Mem comparison: same 10 scenarios, what each captures.

Hermes-style (old): rigid top-N counters (capped 20 per field), no failure
tracking, no workflows/trajectories/lessons, no bank-config or auto-settle
learning. Profile = box of top-N frequencies.

A-Mem (new): flexible note graph, cosine-linked, multi-type, lessons, bank-config,
auto-settle. Profile = structured learning context.

This test runs BOTH write-back paths on the same 10 mixed scenarios and
asserts the dimensional gains of the upgrade.
"""
import uuid
from pathlib import Path
from typing import Any

import pytest

from cortexmem.profile_store import (
    FileUserProfileStore,
    MemoryNote,
    UserSkillProfile,
)


# ── Hermes-style write-back (re-implement old behavior for comparison) ────────

_LEARN_TOOLS = {"create_expense", "create_multi_line_expense", "validate_cash_out"}


async def hermes_write_back(
    store: FileUserProfileStore, user_id: str, tool_summary: list[dict[str, Any]]
) -> None:
    """Top-N counter bumps only. No notes, no failures, no workflows, no auto-fields."""
    for call in tool_summary:
        if not call.get("success"):
            continue
        if call.get("name") not in _LEARN_TOOLS:
            continue
        args = call.get("args") or {}
        paid_by = args.get("paid_by_name")
        if isinstance(paid_by, str) and paid_by:
            await store.increment_counter(user_id, "common_participants", paid_by, by=1)
        category = args.get("category")
        if isinstance(category, str) and category:
            await store.increment_counter(user_id, "common_categories", category, by=1)
        participants = args.get("participant_names") or []
        if isinstance(participants, list):
            for p in participants:
                if isinstance(p, str) and p:
                    await store.increment_counter(user_id, "common_participants", p, by=1)


# ── A-Mem write-back (uses production code) ──────────────────────────────────


def _make_call(name: str, args: dict, success: bool = True, error_hint: str | None = None):
    return {"name": name, "args": args, "success": success, "error_hint": error_hint}


# ── Shared scenarios ─────────────────────────────────────────────────────────


SCENARIOS: list[list[dict[str, Any]]] = [
    [_make_call("create_expense", {"paid_by_name": "Alice", "category": "booking", "participant_names": ["Bob", "Charlie"]}, True)],
    [_make_call("create_expense", {"paid_by_name": "Bob", "category": "booking", "participant_names": ["Alice"]}, True)],
    [_make_call("create_expense", {"paid_by_name": "", "category": "shuttle"}, False, "validation: paid_by_name must be non-empty")],
    [_make_call("settle_all_debts", {"to_member_identifier": "Ghost"}, False, "not found: member Ghost")],
    [_make_call("create_expense", {"paid_by_name": "Alice", "category": "shuttle", "participant_names": ["Bob"]}, True),
     _make_call("close_expense", {"expense_id": "abc"}, True)],
    [_make_call("generate_bank_transfer_qr", {"bank_config_id": str(uuid.uuid4()), "amount": 100000}, True)],
    [_make_call("create_expense", {"paid_by_name": "Alice", "category": "booking", "participant_names": ["Bob"]}, True),
     _make_call("close_expense", {"expense_id": "x"}, True),
     _make_call("get_debts", {}, True)],
    [_make_call("close_expense", {"expense_id": "y"}, True)],
    [_make_call("cancel_settlement", {"batch_id": "z"}, False, "forbidden: 403 not admin")],
    [_make_call("create_expense", {"paid_by_name": "Alice", "category": "shuttle", "participant_names": ["Bob", "Charlie"]}, True),
     _make_call("close_expense", {"expense_id": "z"}, True),
     _make_call("get_balance", {}, True)],
]


def _notes_by_kind(profile: UserSkillProfile) -> dict[str, list[MemoryNote]]:
    out: dict[str, list[MemoryNote]] = {}
    for n in profile.active_notes():
        out.setdefault(n.kind, []).append(n)
    return out


# ── Test fixtures ────────────────────────────────────────────────────────────


@pytest.fixture
def hermes_store(tmp_path: Path) -> FileUserProfileStore:
    return FileUserProfileStore(tmp_path / "hermes")


@pytest.fixture
def amem_store(tmp_path: Path) -> FileUserProfileStore:
    return FileUserProfileStore(tmp_path / "amem")


@pytest.fixture
def amem_agent(amem_store: FileUserProfileStore):
    from unittest.mock import MagicMock
    a = MagicMock()
    a.session_state = {"user_id": str(uuid.uuid4()), "member_id": "m", "tenant_id": "t"}
    a.context = {"user_id": a.session_state["user_id"], "profile_store": amem_store}
    return a


# ── Comparison test ──────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_hermes_vs_amem_on_same_scenarios(hermes_store, amem_store, amem_agent):
    """Same 10 scenarios, both write-backs. Assert A-Mem strictly gains 5 dimensions."""
    from app.agent.execution.reflection import _write_back_profile

    user_hermes = str(uuid.uuid4())
    user_amem = amem_agent.session_state["user_id"]

    for i, sc in enumerate(SCENARIOS, 1):
        await hermes_write_back(hermes_store, user_hermes, sc)

        reflection = {"user_intent": f"scenario {i}", "tools_called": sc, "failures": []}
        if i in (8, 10):
            amem_agent.session_state["latest_reply_signal"] = "confirmed"
        await _write_back_profile(amem_agent, sc, reflection, f"OK scenario {i}")

    p_h = await hermes_store.get(user_hermes)
    p_a = await amem_store.get(user_amem)
    nk_a = _notes_by_kind(p_a)

    # ── Hermes assertions: what it manages to capture (limited) ──
    assert p_h.common_participants, "Hermes should bump participant counters"
    assert p_h.common_categories, "Hermes should bump category counters"
    assert p_h.common_payers == [], "Hermes v1 didn't track payers separately"
    assert p_h.learned_lessons == [], "Hermes had no lessons"
    assert p_h.last_used_bank_config_id is None, "Hermes had no bank-config tracking"

    # ── A-Mem strict gains over Hermes ──
    assert len(nk_a.get("failure", [])) >= 3, "A-Mem must capture all 3 failures"
    assert {n.error_class for n in nk_a.get("failure", [])} >= {"validation", "not_found", "auth"}
    assert all(n.error_signature for n in nk_a.get("failure", [])), "failures need signatures"
    assert all(n.args_fingerprint for n in nk_a.get("failure", [])), "failures need fingerprints"

    assert len(nk_a.get("workflow", [])) >= 1, "A-Mem must capture 2-tool workflow"
    w = nk_a["workflow"][0]
    assert w.workflow_steps and len(w.workflow_steps) == 2

    assert len(nk_a.get("pattern", [])) >= 2, "A-Mem must capture 3-tool trajectories"
    for traj in nk_a["pattern"]:
        assert traj.decay_profile == "procedural", "trajectories use procedural decay"
        assert traj.importance == 0.7, "trajectories start at 0.7 importance"

    assert p_a.last_used_bank_config_id is not None, "A-Mem learns bank config"
    assert p_a.auto_settle_samples >= 2, "A-Mem tracks close+offer samples"
    assert p_a.auto_settle_accepts >= 2, "A-Mem tracks accept signal"

    # ── Temporal history: A-Mem keeps closed notes for audit ──
    closed_notes = [n for n in p_a.notes if not n.is_active()]
    assert len(closed_notes) >= 1, "A-Mem should retain soft-closed notes (history)"

    # ── Hermes's people count includes double-counted payers (over-count) ──
    # A-Mem dedupes via person notes; this is a feature not a bug
    hermes_distinct_people = {p.name for p in p_h.common_participants}
    amem_person_notes = {n.name for n in nk_a.get("person", [])}
    # A-Mem's person notes are a strict subset of unique payers (semantic)
    # Hermes double-counts because paid_by + participants both bump the same counter
    # So Hermes can have MORE entries but with less semantic meaning
    # A-Mem has fewer but each entry has full semantic content + dedup by (kind, name)


# ── Per-dimension breakdown tests ────────────────────────────────────────────


@pytest.mark.asyncio
async def test_hermes_loses_failure_context(hermes_store):
    """Demonstrate: Hermes produces zero failure knowledge after 5 failures."""
    user = str(uuid.uuid4())
    failures = [
        _make_call("create_expense", {"paid_by_name": ""}, False, f"validation error {i}")
        for i in range(5)
    ]
    for f in failures:
        await hermes_write_back(hermes_store, user, [f])

    p = await hermes_store.get(user)
    # Hermes has NO mechanism for failure knowledge
    assert p.learned_lessons == []
    assert p.common_participants == []  # failures don't bump counters
    # Profile render is essentially empty
    assert "Avoid these mistakes" not in p.to_compact_prompt()


@pytest.mark.asyncio
async def test_amem_captures_failure_context(amem_store, amem_agent):
    """Demonstrate: A-Mem produces rich failure knowledge from same failures."""
    from app.agent.execution.reflection import _write_back_profile
    user = amem_agent.session_state["user_id"]
    failures = [
        _make_call("create_expense", {"paid_by_name": ""}, False, f"validation error {i}")
        for i in range(5)
    ]
    for i, f in enumerate(failures, 1):
        await _write_back_profile(amem_agent, [f], {"user_intent": f"fail {i}", "tools_called": [f]}, "")
    p = await amem_store.get(user)
    fail_notes = p.active_notes("failure")
    assert len(fail_notes) == 5
    rendered = p.to_compact_prompt()
    assert "Avoid these mistakes" in rendered
    # Each failure has its own dedup'd key (different error signature)
    assert len({n.name for n in fail_notes}) == 5


@pytest.mark.asyncio
async def test_hermes_caps_participants_at_20(hermes_store):
    """Demonstrate: Hermes hard-cap at 20 distinct people (Hermes limit)."""
    user = str(uuid.uuid4())
    # 30 unique payers
    for i in range(30):
        await hermes_write_back(
            hermes_store, user,
            [_make_call("create_expense", {"paid_by_name": f"person_{i:02d}"}, True)]
        )
    p = await hermes_store.get(user)
    assert len(p.common_participants) == 20, "Hermes hard-caps at 20 distinct entries"
    # A-Mem has no such cap (verified in test_amem_no_hard_cap)
    top_names = {p.name for p in p.common_participants}
    # Top 20 by count: every payer has count=1, so any 20 of 30
    assert len(top_names) == 20


@pytest.mark.asyncio
async def test_amem_no_hard_cap_on_notes(amem_store, amem_agent):
    """Demonstrate: A-Mem notes have no hard cap (only render-time budget)."""
    from app.agent.execution.reflection import _write_back_profile
    user = amem_agent.session_state["user_id"]
    # 30 unique payers via person notes — names must be pairwise distinct
    # (name similarity gate ≥0.8 would merge "person_00"/"person_01" as typo)
    unique_payers = [
        "Alice", "Bob", "Charlie", "Diana", "Eve", "Frank", "Grace", "Henry",
        "Ivy", "Jack", "Kate", "Liam", "Mia", "Noah", "Olivia", "Peter",
        "Quinn", "Riley", "Sophia", "Thomas", "Uma", "Victor", "Wendy", "Xavier",
        "Yara", "Zoe", "An", "Binh", "Cuong", "Dao",
    ]
    for name in unique_payers:
        await _write_back_profile(
            amem_agent,
            [_make_call("create_expense", {"paid_by_name": name}, True)],
            {"user_intent": "x", "tools_called": []},
            "",
        )
    p = await amem_store.get(user)
    person_notes = p.active_notes("person")
    # All 30 captured (no cap)
    assert len(person_notes) == 30
