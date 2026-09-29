"""Unit tests for agents/scripts/scenario_runner.py.

Pure logic: schema validation, must-call/forbid/ordering assertions,
multi-turn tool accumulation, cleanup prefix filtering, setup fail-fast,
run with mocked agent. No real DB, no real LLM.
"""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from scripts.scenario_runner import (
    Scenario,
    Turn,
    SchemaError,
    SetupError,
    assert_trace,
    load_scenarios,
    setup_tenant,
    cleanup,
)


# ---------- helpers ----------

def _tool(name: str, **args) -> MagicMock:
    """Build a stub tool-call record matching Agno 3.x result.tools[].tool_name shape."""
    t = MagicMock()
    t.tool_name = name
    t.args = args
    t.result = AsyncMock(return_value="ok")()
    return t


def _minimal_scenario_dict() -> dict:
    return {
        "id": "list_members",
        "description": "list members smoke",
        "model": "gpt-4o-mini",
        "turns": [
            {"user_msg": "list members", "must_call": ["list_members"]}
        ],
    }


# ---------- schema + load ----------

def test_load_minimal_valid_scenario(tmp_path: Path):
    p = tmp_path / "ok.json"
    p.write_text(json.dumps(_minimal_scenario_dict()))
    scenarios = load_scenarios([p])
    assert len(scenarios) == 1
    s = scenarios[0]
    assert s.id == "list_members"
    assert s.description == "list members smoke"
    assert s.model == "gpt-4o-mini"
    assert len(s.turns) == 1
    t = s.turns[0]
    assert t.user_msg == "list members"
    assert t.must_call == ["list_members"]
    assert t.forbid == []
    assert t.must_call_in_order is True
    assert t.must_have_args == {}


def test_load_rejects_missing_user_msg(tmp_path: Path):
    p = tmp_path / "bad.json"
    p.write_text(json.dumps({
        "id": "x", "description": "x",
        "turns": [{"must_call": ["list_members"]}],
    }))
    with pytest.raises(SchemaError) as ei:
        load_scenarios([p])
    assert "user_msg" in str(ei.value).lower()


def test_load_rejects_duplicate_scenario_ids(tmp_path: Path):
    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    payload = _minimal_scenario_dict()
    a.write_text(json.dumps(payload))
    b.write_text(json.dumps(payload))
    with pytest.raises(SchemaError) as ei:
        load_scenarios([a, b])
    assert "duplicate" in str(ei.value).lower()


def test_load_handles_missing_turn_fields_with_defaults(tmp_path: Path):
    p = tmp_path / "ok.json"
    p.write_text(json.dumps({
        "id": "x", "description": "x",
        "turns": [{"user_msg": "hi"}],
    }))
    s = load_scenarios([p])[0]
    assert s.turns[0].must_call == []
    assert s.turns[0].forbid == []


# ---------- assertion logic ----------

def test_assert_must_call_matched_passes():
    s = Scenario(id="x", description="x", model="m", turns=[
        Turn(user_msg="hi", must_call=["list_members"]),
    ])
    trace = {"x": [_tool("list_members")]}
    failures = assert_trace(trace, s)
    assert failures == []


def test_assert_must_call_missing_fails_with_helpful_diff():
    s = Scenario(id="x", description="x", model="m", turns=[
        Turn(user_msg="hi", must_call=["list_members", "summarize"]),
    ])
    trace = {"x": [_tool("list_members")]}  # summarize missing
    failures = assert_trace(trace, s)
    assert any(f.kind == "missing_tool" and f.tool == "summarize" for f in failures)
    assert any("summarize" in f.detail for f in failures)


def test_assert_forbid_called_fails():
    s = Scenario(id="x", description="x", model="m", turns=[
        Turn(user_msg="hi", forbid=["settle_all_debts"]),
    ])
    trace = {"x": [_tool("settle_all_debts")]}
    failures = assert_trace(trace, s)
    assert any(f.kind == "forbidden_tool" and f.tool == "settle_all_debts" for f in failures)


def test_assert_ordering_broken_fails():
    s = Scenario(id="x", description="x", model="m", turns=[
        Turn(
            user_msg="hi",
            must_call=["create_expense", "split_bill"],
            must_call_in_order=True,
        ),
    ])
    # split_bill came before create_expense
    trace = {"x": [_tool("split_bill"), _tool("create_expense")]}
    failures = assert_trace(trace, s)
    assert any(f.kind == "wrong_order" for f in failures)


def test_assert_ordering_relaxed_when_false():
    s = Scenario(id="x", description="x", model="m", turns=[
        Turn(
            user_msg="hi",
            must_call=["create_expense", "split_bill"],
            must_call_in_order=False,
        ),
    ])
    trace = {"x": [_tool("split_bill"), _tool("create_expense")]}
    failures = assert_trace(trace, s)
    assert failures == []


def test_assert_must_have_args_matched():
    s = Scenario(id="x", description="x", model="m", turns=[
        Turn(
            user_msg="hi",
            must_call=["create_expense"],
            must_have_args={"create_expense": {"total_amount": 100000}},
        ),
    ])
    trace = {"x": [_tool("create_expense", total_amount=100000, currency="VND")]}
    assert assert_trace(trace, s) == []


def test_assert_must_have_args_missing_fails():
    s = Scenario(id="x", description="x", model="m", turns=[
        Turn(
            user_msg="hi",
            must_call=["create_expense"],
            must_have_args={"create_expense": {"total_amount": 100000}},
        ),
    ])
    trace = {"x": [_tool("create_expense", total_amount=0)]}  # wrong value
    failures = assert_trace(trace, s)
    assert any(f.kind == "missing_arg" for f in failures)


# ---------- multi-turn accumulation ----------

def test_multi_turn_each_turn_has_own_trace():
    s = Scenario(id="x", description="x", model="m", turns=[
        Turn(user_msg="turn-1", must_call=["list_members"]),
        Turn(user_msg="turn-2", must_call=["create_expense"]),
    ])
    trace = {
        "x/0": [_tool("list_members")],
        "x/1": [_tool("create_expense", total_amount=50000)],
    }
    failures = assert_trace(trace, s)
    assert failures == []


def test_multi_turn_late_failure_surfaced():
    s = Scenario(id="x", description="x", model="m", turns=[
        Turn(user_msg="turn-1", must_call=["list_members"]),
        Turn(user_msg="turn-2", must_call=["create_expense"]),
    ])
    trace = {
        "x/0": [_tool("list_members")],
        "x/1": [_tool("list_members")],  # wrong tool on turn 2
    }
    failures = assert_trace(trace, s)
    assert any(f.kind == "missing_tool" and f.tool == "create_expense" and f.turn_index == 1
               for f in failures)


# ---------- setup fail-fast ----------

@pytest.mark.asyncio
async def test_setup_raises_when_no_admin_member():
    db = AsyncMock()
    res = MagicMock()
    res.scalar_one_or_none.return_value = None
    db.execute = AsyncMock(return_value=res)
    db.__aenter__ = AsyncMock(return_value=db)
    db.__aexit__ = AsyncMock(return_value=False)

    with pytest.raises(SetupError) as ei:
        await setup_tenant(db)
    assert "owner" in str(ei.value).lower() or "admin" in str(ei.value).lower()


# ---------- cleanup filter ----------

@pytest.mark.asyncio
async def test_cleanup_only_targets_prefix_entities():
    db = AsyncMock()
    db.execute = AsyncMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()
    seen_sql = []

    async def _capture(*args, **kwargs):
        seen_sql.append((args, kwargs))
        return MagicMock()

    db.execute.side_effect = _capture
    db.commit = AsyncMock()

    await cleanup(db, prefix="sim-deadbeef", own_tenant_id="tid-own")
    # Should issue DELETE ... WHERE name LIKE :pat with pat=sim-deadbeef%
    assert seen_sql, "no cleanup queries issued"
    blob_args = " ".join(str(a) for c in seen_sql for a in c[0])
    blob_kwargs = " ".join(str(v) for c in seen_sql for v in c[1].values())
    blob = blob_args + " " + blob_kwargs
    assert "sim-deadbeef" in blob or "tid-own" in blob
