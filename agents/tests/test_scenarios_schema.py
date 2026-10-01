"""Validate every scenario file under agents/scenarios/ conforms to the schema.

Phase 03 replaces placeholder files with real 20 scenarios; this test
ensures no scenario ever ships broken.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from scripts.scenario_runner import load_scenarios, SchemaError

SCENARIOS_DIR = Path(__file__).resolve().parent.parent / "scenarios"


@pytest.mark.skipif(
    not SCENARIOS_DIR.exists() or not any(SCENARIOS_DIR.glob("*.json")),
    reason="no scenarios authored yet (phase 03 fills this dir)",
)
def test_all_scenarios_load_with_valid_schema():
    files = sorted(SCENARIOS_DIR.glob("*.json"))
    assert files, "no scenario files"
    try:
        scenarios = load_scenarios(files)
    except SchemaError as exc:
        pytest.fail(f"scenario schema invalid: {exc}")
    # No duplicate IDs across the dir.
    ids = [s.id for s in scenarios]
    assert len(ids) == len(set(ids)), f"duplicate scenario ids: {ids}"
    # Every scenario has at least one turn.
    for s in scenarios:
        assert s.turns, f"scenario {s.id!r} has zero turns"
