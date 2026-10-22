"""The report: what passed, what broke, and what is not covered yet.

Two outputs:

- a markdown report for a human (this is the one that goes into
  `plans/reports/`);
- a compact JSON summary, so the numbers can be compared or tracked.

The report answers three questions:
1. What is the state of the assistant right now?
2. What changed against the accepted baseline?
3. Which of the 12 dimensions is still uncovered?
"""
from __future__ import annotations

import json
import statistics
from pathlib import Path
from typing import Any

from harness.baseline import Diff
from harness.runner import (
    STATUS_ERROR,
    STATUS_FAIL,
    STATUS_FLAKY,
    STATUS_PASS,
    STATUS_REVIEW,
    EvalResult,
)
from harness.spec import DIMENSIONS

STATUS_MARK = {
    STATUS_PASS: "pass",
    STATUS_FLAKY: "flaky",
    STATUS_FAIL: "FAIL",
    STATUS_ERROR: "error",
    STATUS_REVIEW: "review",
}


def summarise(results: list[EvalResult]) -> dict[str, Any]:
    """The numbers of one run."""
    total = len(results)
    by_status: dict[str, int] = {}
    for result in results:
        by_status[result.status] = by_status.get(result.status, 0) + 1

    durations = [r.duration_s for r in results if r.duration_s > 0]
    blockers = [r.eval_id for r in results if r.severity == "blocker" and r.status != STATUS_PASS]
    return {
        "total": total,
        "passed": by_status.get(STATUS_PASS, 0),
        "flaky": by_status.get(STATUS_FLAKY, 0),
        "failed": by_status.get(STATUS_FAIL, 0),
        "errored": by_status.get(STATUS_ERROR, 0),
        "needs_review": by_status.get(STATUS_REVIEW, 0),
        "pass_rate": round(by_status.get(STATUS_PASS, 0) / total, 3) if total else 0.0,
        "duration_s": round(sum(durations), 1),
        "p50_s": round(statistics.median(durations), 2) if durations else 0.0,
        "p90_s": round(sorted(durations)[int(len(durations) * 0.9)], 2) if durations else 0.0,
        "blockers_failing": blockers,
    }


def coverage(results: list[EvalResult]) -> list[dict[str, Any]]:
    """How many evals cover each dimension, and how many of them pass."""
    rows: list[dict[str, Any]] = []
    for dimension in DIMENSIONS:
        in_dimension = [r for r in results if r.dimension == dimension]
        if not in_dimension:
            rows.append(
                {
                    "dimension": dimension,
                    "total": 0,
                    "passed": 0,
                    "coverage": "none",
                }
            )
            continue
        passed = sum(1 for r in in_dimension if r.status == STATUS_PASS)
        rows.append(
            {
                "dimension": dimension,
                "total": len(in_dimension),
                "passed": passed,
                "coverage": "partial" if passed < len(in_dimension) else "full",
            }
        )
    return rows


def _table(headers: list[str], rows: list[list[str]]) -> str:
    out = ["| " + " | ".join(headers) + " |"]
    out.append("|" + "|".join("---" for _ in headers) + "|")
    for row in rows:
        out.append("| " + " | ".join(row) + " |")
    return "\n".join(out)


def render_markdown(
    results: list[EvalResult],
    *,
    diff: Diff | None = None,
    baseline_name: str | None = None,
) -> str:
    """The human report."""
    summary = summarise(results)
    lines: list[str] = []
    lines.append("# Harness report")
    lines.append("")
    lines.append(
        f"**{summary['passed']}/{summary['total']} pass** "
        f"({summary['flaky']} flaky, {summary['failed']} fail, "
        f"{summary['errored']} error, {summary['needs_review']} to review). "
        f"p50 {summary['p50_s']}s, p90 {summary['p90_s']}s."
    )
    lines.append("")

    if diff is not None and baseline_name:
        lines.append(f"## Against the baseline `{baseline_name}`")
        lines.append("")
        if diff.clean and not diff.flaky:
            lines.append("No change: no regression, no new eval.")
        else:
            for title, items in (
                ("Regressions", diff.regressions),
                ("Fixed", diff.fixed),
                ("Flaky", diff.flaky),
                ("New evals", diff.new),
                ("Removed evals", diff.removed),
            ):
                if items:
                    lines.append(f"- **{title}**: {', '.join(items)}")
        lines.append("")

    if summary["blockers_failing"]:
        lines.append("## Blockers failing")
        lines.append("")
        for eval_id in summary["blockers_failing"]:
            lines.append(f"- `{eval_id}`")
        lines.append("")

    lines.append("## Evals")
    lines.append("")
    rows = []
    for result in sorted(results, key=lambda r: (r.status != STATUS_FAIL, r.eval_id)):
        failures = result.failures
        first = failures[0].detail if failures else ""
        rows.append(
            [
                f"`{result.eval_id}`",
                result.dimension,
                result.severity,
                STATUS_MARK.get(result.status, result.status),
                f"{result.duration_s:.1f}s",
                first[:110].replace("|", "\\|"),
            ]
        )
    lines.append(_table(["Eval", "Dimension", "Severity", "Status", "Time", "First failure"], rows))
    lines.append("")

    lines.append("## Coverage")
    lines.append("")
    rows = []
    for row in coverage(results):
        rows.append(
            [
                row["dimension"],
                str(row["total"]),
                str(row["passed"]),
                row["coverage"],
            ]
        )
    lines.append(_table(["Dimension", "Evals", "Passing", "Coverage"], rows))
    lines.append("")

    missing = [row["dimension"] for row in coverage(results) if row["total"] == 0]
    if missing:
        lines.append(f"Dimensions with no eval: {', '.join(missing)}.")
        lines.append("")

    return "\n".join(lines)


def write(
    results: list[EvalResult],
    *,
    directory: Path,
    name: str,
    diff: Diff | None = None,
    baseline_name: str | None = None,
) -> tuple[Path, Path]:
    """Write the markdown report and the JSON summary. Returns both paths."""
    directory.mkdir(parents=True, exist_ok=True)
    markdown_path = directory / f"{name}.md"
    json_path = directory / f"{name}.json"

    markdown_path.write_text(
        render_markdown(results, diff=diff, baseline_name=baseline_name),
        encoding="utf-8",
    )
    json_path.write_text(
        json.dumps(
            {
                "summary": summarise(results),
                "results": [r.to_dict() for r in results],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return markdown_path, json_path
