"""Baselines: what "working" looked like the last time we accepted it.

A baseline is a JSON snapshot of a run. Comparing a fresh run against
it is the difference between "16 of 30 passed" and "the three evals that
regressed are X, Y and Z".

The snapshot is small on purpose: the per-eval status, the dimension and
the severity, so a diff stays readable.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from harness.runner import EvalResult

BASELINE_DIR = Path(__file__).resolve().parent.parent / "harness-baselines"


@dataclass
class Baseline:
    """A snapshot of one run."""

    name: str
    created_at: str = ""
    results: dict[str, dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "created_at": self.created_at,
            "results": self.results,
        }


def snapshot(results: list[EvalResult], name: str) -> Baseline:
    return Baseline(
        name=name,
        created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        results={r.eval_id: r.to_dict() for r in results},
    )


def save(baseline: Baseline, directory: Path | None = None) -> Path:
    target_dir = directory or BASELINE_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    path = target_dir / f"{baseline.name}.json"
    path.write_text(
        json.dumps(baseline.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path


def load(name: str, directory: Path | None = None) -> Baseline:
    target_dir = directory or BASELINE_DIR
    path = target_dir / f"{name}.json"
    if not path.is_file():
        raise FileNotFoundError(f"no baseline named {name!r} in {target_dir}")
    data = json.loads(path.read_text(encoding="utf-8"))
    return Baseline(
        name=data.get("name", name),
        created_at=data.get("created_at", ""),
        results=data.get("results", {}),
    )


def list_baselines(directory: Path | None = None) -> list[str]:
    target_dir = directory or BASELINE_DIR
    if not target_dir.is_dir():
        return []
    return sorted(p.stem for p in target_dir.glob("*.json"))


@dataclass
class Diff:
    """The difference between a baseline and a fresh run."""

    regressions: list[str] = field(default_factory=list)
    fixed: list[str] = field(default_factory=list)
    flaky: list[str] = field(default_factory=list)
    new: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)

    @property
    def clean(self) -> bool:
        return not self.regressions and not self.new and not self.removed


def compare(baseline: Baseline, results: list[EvalResult]) -> Diff:
    """Diff a fresh run against the baseline."""
    diff = Diff()
    current = {r.eval_id: r.to_dict() for r in results}

    for eval_id, entry in current.items():
        old = baseline.results.get(eval_id)
        if old is None:
            diff.new.append(eval_id)
            continue
        _compare_entry(diff, eval_id, old, entry)

    diff.removed.extend(e for e in baseline.results if e not in current)

    return diff


def _compare_entry(
    diff: Diff,
    eval_id: str,
    old: dict[str, Any],
    entry: dict[str, Any],
) -> None:
    """Sort one eval into the buckets of the diff."""
    old_status = old.get("status")
    new_status = entry.get("status")
    if old_status == new_status:
        if new_status == "flaky":
            diff.flaky.append(eval_id)
        else:
            diff.unchanged.append(eval_id)
        return
    _classify_status_change(diff, eval_id, old_status, new_status)


def _classify_status_change(
    diff: Diff,
    eval_id: str,
    old_status: Any,
    new_status: Any,
) -> None:
    """Sort one eval whose status changed into the buckets of the diff."""
    if old_status in ("pass", "flaky") and new_status in ("fail", "error"):
        diff.regressions.append(eval_id)
    elif old_status in ("fail", "error") and new_status in ("pass", "flaky"):
        diff.fixed.append(eval_id)
    else:
        diff.flaky.append(eval_id)
