"""The eval format: loading, validation and the defaults."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness.spec import (
    DIMENSIONS,
    GRADERS,
    SEVERITIES,
    SchemaError,
    find_eval_files,
    load_evals,
)


def _write(tmp_path: Path, payload: dict, name: str = "eval.json") -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_minimal_eval_loads_with_defaults():
    path = _write(
        Path("/tmp"),
        {"id": "x", "description": "d", "turns": [{"user_msg": "hi"}]},
    )
    evals = load_evals([path])
    assert len(evals) == 1
    eval_ = evals[0]
    assert eval_.id == "x"
    assert eval_.dimension in DIMENSIONS
    assert eval_.severity in SEVERITIES
    assert eval_.grader in GRADERS
    assert eval_.pass_at == 1
    assert eval_.act_as == "owner"
    assert eval_.setup == []


def test_turn_defaults_are_empty():
    path = _write(
        Path("/tmp"),
        {"id": "x", "description": "d", "turns": [{"user_msg": "hi"}]},
    )
    turn = load_evals([path])[0].turns[0]
    assert turn.must_call == []
    assert turn.must_call_any == []
    assert turn.forbid == []
    assert turn.answer_must_contain == []
    assert turn.max_seconds is None
    assert turn.delay_seconds == 0.0


def test_unknown_dimension_is_rejected():
    path = _write(
        Path("/tmp"),
        {
            "id": "x",
            "description": "d",
            "dimension": "made-up",
            "turns": [{"user_msg": "hi"}],
        },
    )
    with pytest.raises(SchemaError):
        load_evals([path])


def test_unknown_grader_is_rejected():
    path = _write(
        Path("/tmp"),
        {
            "id": "x",
            "description": "d",
            "grader": "vibes",
            "turns": [{"user_msg": "hi"}],
        },
    )
    with pytest.raises(SchemaError):
        load_evals([path])


def test_duplicate_ids_are_rejected(tmp_path: Path):
    payload = {"id": "x", "description": "d", "turns": [{"user_msg": "hi"}]}
    a = _write(tmp_path, payload, "a.json")
    b = _write(tmp_path, payload, "b.json")
    with pytest.raises(SchemaError):
        load_evals([a, b])


def test_missing_user_msg_is_rejected(tmp_path: Path):
    path = _write(tmp_path, {"id": "x", "description": "d", "turns": [{"must_call": []}]})
    with pytest.raises(SchemaError):
        load_evals([path])


def test_every_scenario_file_loads():
    """The shipped corpus has to stay valid."""
    directory = Path(__file__).resolve().parent.parent / "scenarios"
    files = find_eval_files([directory])
    assert files, "no scenario files found"
    evals = load_evals(files)
    assert len(evals) == len(files)
    for eval_ in evals:
        assert eval_.dimension in DIMENSIONS
        assert eval_.severity in SEVERITIES
        assert eval_.turns
