"""Command line for the eval harness.

    python scripts/harness.py list
    python scripts/harness.py run --filter debt --trials 2
    python scripts/harness.py run --baseline current --save current
    python scripts/harness.py compare current
    python scripts/harness.py coverage

The harness talks to the running dev stack, so the stack has to be up:

    docker compose -f docker-compose.dev.yml -f docker-compose.e2e.yml up -d
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

AGENTS_DIR = Path(__file__).resolve().parent.parent
if str(AGENTS_DIR) not in sys.path:
    sys.path.insert(0, str(AGENTS_DIR))

import json  # noqa: E402

from harness import baseline as baseline_mod  # noqa: E402
from harness import report as report_mod  # noqa: E402
from harness.runner import run_corpus  # noqa: E402
from harness.spec import find_eval_files, load_evals  # noqa: E402

DEFAULT_EVAL_DIRS = (AGENTS_DIR / "scenarios", AGENTS_DIR / "evals")
DEFAULT_REPORT_DIR = AGENTS_DIR / ".tmp" / "harness"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="harness", description=__doc__)
    parser.add_argument(
        "--eval-dir",
        action="append",
        dest="eval_dirs",
        default=None,
        help=(
            "a directory holding the eval files; repeatable. "
            "Defaults to agents/scenarios and agents/evals."
        ),
    )
    parser.add_argument(
        "--report-dir",
        default=str(DEFAULT_REPORT_DIR),
        help="where the report and the JSON summary are written",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="list the evals and their dimensions")

    run = sub.add_parser("run", help="run the corpus against the live stack")
    run.add_argument("--filter", default="", help="only run evals whose id contains this")
    run.add_argument("--dimension", default="", help="only run evals of this dimension")
    run.add_argument(
        "--trials",
        type=int,
        default=None,
        help="trials per eval (defaults to the eval's pass_at)",
    )
    run.add_argument("--save", default="", help="save the run as this baseline")
    run.add_argument(
        "--baseline",
        default="",
        help="compare the run against this baseline and report the diff",
    )
    run.add_argument("--name", default="run", help="name of the report files")

    compare = sub.add_parser("compare", help="compare the last run with a baseline")
    compare.add_argument("baseline", help="the baseline to compare against")
    compare.add_argument(
        "--run",
        default="last",
        help="the JSON summary of the run to compare (agents/.tmp/harness/last.json)",
    )

    sub.add_parser("coverage", help="show the dimension coverage of the corpus")

    rules = sub.add_parser(
        "check-rules", help="compare the skill rules with the MCP tool catalogue"
    )
    rules.add_argument(
        "--skills-dir",
        default=str(AGENTS_DIR / "courtpay_agents" / "agent" / "skills"),
        help="the skill directory to read",
    )
    rules.add_argument(
        "--offline",
        action="store_true",
        help="read tool signatures from the MCP register source instead of the live server",
    )
    return parser


def _eval_dirs(args: argparse.Namespace) -> list[Path]:
    if args.eval_dirs:
        return [Path(d) for d in args.eval_dirs]
    return list(DEFAULT_EVAL_DIRS)


def _load(args: argparse.Namespace):
    paths = find_eval_files(_eval_dirs(args))
    return load_evals(paths)


def _print_eval_list(evals) -> None:
    print(f"{len(evals)} evals")
    for eval_ in evals:
        print(
            f"  {eval_.id:32} {eval_.dimension:18} {eval_.severity:8} "
            f"grader={eval_.grader:6} turns={len(eval_.turns)}"
        )


def _print_coverage(evals) -> None:
    from harness.report import coverage
    from harness.runner import EvalResult

    rows = coverage(
        [
            EvalResult(
                eval_id=e.id,
                dimension=e.dimension,
                severity=e.severity,
                grader=e.grader,
                status="pass",
            )
            for e in evals
        ]
    )
    for row in rows:
        mark = "OK " if row["total"] else "-- "
        print(f"  {mark}{row['dimension']:20} {row['total']:3} evals")


def _print_diff(diff) -> None:
    for title, items in (
        ("regressions", diff.regressions),
        ("fixed", diff.fixed),
        ("flaky", diff.flaky),
        ("new", diff.new),
        ("removed", diff.removed),
    ):
        if items:
            print(f"  {title}: {', '.join(items)}")
    if diff.clean and not diff.flaky:
        print("  no change against the baseline")


def _match_filter(evals, args: argparse.Namespace) -> list:
    """The evals whose id contains the `--filter` substring."""
    if not args.filter:
        return evals
    return [e for e in evals if args.filter in e.id]


def _match_dimension(evals, args: argparse.Namespace) -> list:
    """The evals of the `--dimension` dimension."""
    if not args.dimension:
        return evals
    return [e for e in evals if e.dimension == args.dimension]


def _select_evals(evals, args: argparse.Namespace) -> list:
    """Apply the `--filter` and `--dimension` filters."""
    evals = _match_filter(evals, args)
    evals = _match_dimension(evals, args)
    return evals


def _print_result(result) -> None:
    """One line per eval result, plus its first two failures."""
    mark = {
        "pass": "ok",
        "flaky": "~~",
        "fail": "!!",
        "error": "!!",
        "needs_review": "??",
    }
    print(
        f"  {mark.get(result.status, '  ')} {result.eval_id:32} "
        f"{result.duration_s:6.1f}s  {result.status}"
    )
    for failure in result.failures[:2]:
        print(f"       - {failure.kind}: {failure.detail[:140]}")


def _baseline_diff(results, baseline_name: str | None):
    """Compare the run against a baseline; None when there is none to compare."""
    if not baseline_name:
        return None
    try:
        return baseline_mod.compare(baseline_mod.load(baseline_name), results)
    except FileNotFoundError as exc:
        print(f"  (no baseline: {exc})")
        return None


def _write_report(
    results,
    report_dir: Path,
    name: str,
    diff,
    baseline_name: str | None,
) -> Path:
    """Write the report and the "last" summary; returns the markdown path."""
    markdown_path, json_path = report_mod.write(
        results,
        directory=report_dir,
        name=name,
        diff=diff,
        baseline_name=baseline_name,
    )
    # The "last" summary is what `compare` reads.
    (report_dir / "last.json").write_text(
        json_path.read_text(encoding="utf-8"), encoding="utf-8"
    )
    return markdown_path


def _save_baseline(args: argparse.Namespace, results) -> None:
    """Save the run as a baseline when `--save` was given."""
    if args.save:
        path = baseline_mod.save(baseline_mod.snapshot(results, args.save))
        print(f"baseline saved: {path}")


def _print_run_summary(results) -> None:
    """Print the one-line summary of the run."""
    summary = report_mod.summarise(results)
    print(
        f"\n{summary['passed']}/{summary['total']} pass, "
        f"{summary['flaky']} flaky, {summary['failed']} fail, "
        f"{summary['errored']} error, {summary['needs_review']} to review"
    )


def _print_baseline_diff(diff, baseline_name: str | None) -> None:
    """Print the baseline comparison, when there is one."""
    if diff is not None:
        print(f"against baseline {baseline_name}:")
        _print_diff(diff)


def _has_failures(results) -> bool:
    """True when at least one eval failed or errored."""
    failed = [r for r in results if r.status in ("fail", "error")]
    return bool(failed)


async def _run(args: argparse.Namespace) -> int:
    from scripts.scenario_seed import seed_scenario_tenant

    evals = _select_evals(_load(args), args)
    if not evals:
        print("no evals to run")
        return 2

    print(f"running {len(evals)} evals against {[str(d) for d in _eval_dirs(args)]}")

    results = await run_corpus(
        evals,
        seed_tenant=seed_scenario_tenant,
        trials=args.trials,
        on_result=_print_result,
    )

    report_dir = Path(args.report_dir)
    baseline_name = args.baseline or None
    diff = _baseline_diff(results, baseline_name)

    markdown_path = _write_report(results, report_dir, args.name, diff, baseline_name)

    _save_baseline(args, results)

    _print_run_summary(results)
    print(f"report: {markdown_path}")
    _print_baseline_diff(diff, baseline_name)

    return 1 if _has_failures(results) else 0


def _compare(args: argparse.Namespace) -> int:
    run_path = Path(args.report_dir) / f"{args.run}.json"
    if not run_path.is_file():
        print(f"no run summary at {run_path}")
        return 2
    data = json.loads(run_path.read_text(encoding="utf-8"))
    from harness.runner import EvalResult

    results = [
        EvalResult(
            eval_id=entry["eval_id"],
            dimension=entry["dimension"],
            severity=entry["severity"],
            grader=entry["grader"],
            status=entry["status"],
            duration_s=entry.get("duration_s", 0.0),
        )
        for entry in data["results"]
    ]
    diff = baseline_mod.compare(baseline_mod.load(args.baseline), results)
    _print_diff(diff)
    return 1 if diff.regressions else 0


def _check_rules(args: argparse.Namespace) -> int:
    from courtpay_agents.agent.tools.mcp_catalog import available_tool_schemas
    from harness.rules import check_rules, load_mcp_tool_schemas

    schemas = load_mcp_tool_schemas() if args.offline else available_tool_schemas()
    if not schemas and not args.offline:
        schemas = load_mcp_tool_schemas()
    if not schemas:
        print("the MCP tool catalogue is not reachable — is the stack up?")
        return 2
    issues = check_rules(schemas, Path(args.skills_dir))
    for issue in issues:
        print(
            f"  {issue.kind:20} {issue.skill:16} {issue.tool:32} "
            f"line {issue.line}: {issue.detail}"
        )
    print(f"{len(issues)} issue(s) in the skill rules")
    return 1 if issues else 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "list":
        _print_eval_list(_load(args))
        return 0
    if args.command == "coverage":
        _print_coverage(_load(args))
        return 0
    if args.command == "check-rules":
        return _check_rules(args)
    if args.command == "compare":
        return _compare(args)
    if args.command == "run":
        return asyncio.run(_run(args))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
