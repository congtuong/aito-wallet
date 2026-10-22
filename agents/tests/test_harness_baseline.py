"""The baseline: what changed against the accepted run."""
from __future__ import annotations

from harness.baseline import compare, load, save, snapshot
from harness.runner import EvalResult


def _result(eval_id: str, status: str) -> EvalResult:
    return EvalResult(
        eval_id=eval_id,
        dimension="business-logic",
        severity="major",
        grader="code",
        status=status,
    )


def test_a_regression_is_named():
    base = snapshot([_result("a", "pass"), _result("b", "pass")], "base")
    now = [_result("a", "fail"), _result("b", "pass")]

    diff = compare(base, now)

    assert diff.regressions == ["a"]
    assert diff.unchanged == ["b"]


def test_a_fixed_eval_is_reported():
    base = snapshot([_result("a", "fail")], "base")
    diff = compare(base, [_result("a", "pass")])

    assert diff.fixed == ["a"]


def test_a_new_eval_is_reported():
    base = snapshot([_result("a", "pass")], "base")
    diff = compare(base, [_result("a", "pass"), _result("b", "pass")])

    assert diff.new == ["b"]


def test_a_removed_eval_is_reported():
    base = snapshot([_result("a", "pass"), _result("b", "pass")], "base")
    diff = compare(base, [_result("a", "pass")])

    assert diff.removed == ["b"]


def test_a_flaky_status_is_not_a_regression():
    base = snapshot([_result("a", "flaky")], "base")
    diff = compare(base, [_result("a", "flaky")])

    assert diff.flaky == ["a"]
    assert diff.regressions == []


def test_a_baseline_round_trips(tmp_path):
    base = snapshot([_result("a", "pass")], "round-trip")
    path = save(base, tmp_path)

    loaded = load("round-trip", tmp_path)

    assert path.is_file()
    assert loaded.results["a"]["status"] == "pass"
