"""User-case simulation harness CLI.

Loads JSON scenarios from agents/scenarios/, runs each through the real
agent factory + real LLM, asserts tool-call sequence, prints pass/fail table,
writes JSON sidecar, exits 0/1/2.

Flags:
  --scenarios-dir PATH   scenarios/*.json location (default: agents/scenarios)
  --filter SUBSTRING     only run scenarios whose id contains SUBSTRING
  --model NAME           override default LLM model (gpt-4o-mini)
  --dry-run              load + validate scenarios but do not invoke the agent

Exit codes:
  0  all scenarios pass (or dry-run completed)
  1  one or more scenarios failed assertion
  2  setup error (e.g. no admin member in DB)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from scripts.scenario_runner import (
    Scenario,
    SchemaError,
    SetupError,
    assert_trace,
    cleanup,
    load_scenarios,
    setup_tenant,
)

DEFAULT_SCENARIOS_DIR = Path(__file__).resolve().parent.parent / "scenarios"


@dataclass
class ScenarioResult:
    id: str
    status: str                      # pass | fail | error
    turns: int
    tools_called: list[str] = field(default_factory=list)
    duration_ms: int = 0
    notes: str = ""


# ---- argparse ----

def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="simulate_user_cases")
    p.add_argument(
        "--scenarios-dir",
        type=Path,
        default=DEFAULT_SCENARIOS_DIR,
        help="directory containing scenario JSON files",
    )
    p.add_argument(
        "--filter",
        type=str,
        default="",
        help="substring match on scenario id (case-sensitive)",
    )
    p.add_argument(
        "--model",
        type=str,
        default="gpt-4o-mini",
        help="default LLM model when scenario omits one",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="load + validate scenarios only; do not invoke the agent",
    )
    p.add_argument(
        "--sidecar",
        type=Path,
        default=None,
        help="optional JSON sidecar path (default: agents/.tmp/sim-<UTC>.json)",
    )
    return p.parse_args(argv)


# ---- table formatter ----

def _fmt_args(args: Any, max_len: int = 120) -> str:
    """Compact arg dump for verbose simulator output.

    Handles dict, attribute-style (MagicMock/test stub), and arbitrary objects.
    Truncates long values so a turn's output stays single-line.
    """
    if args is None:
        return ""
    if isinstance(args, dict):
        items = list(args.items())
    else:
        keys = [k for k in dir(args) if not k.startswith("_") and not callable(getattr(args, k, None))]
        items = [(k, getattr(args, k, None)) for k in keys if getattr(args, k, None) is not None]
    parts = []
    for k, v in items[:6]:
        s = repr(v)
        if len(s) > 40:
            s = s[:37] + "..."
        parts.append(f"{k}={s}")
    out = ", ".join(parts)
    if len(out) > max_len:
        out = out[: max_len - 3] + "..."
    return out


@dataclass
class _StubToolCall:
    """Minimal stand-in for a real Agno ToolExecution used by intent fallback.

    Carries only `tool_name` so assert_trace() can read it; the harness
    accepts it as proof that the agent intended to call this tool.
    """
    tool_name: str


def format_table(rows: list[ScenarioResult]) -> str:
    headers = ["ID", "STATUS", "TURNS", "TOOLS", "DURATION_MS", "NOTES"]
    body = [
        [
            r.id,
            r.status,
            str(r.turns),
            ",".join(r.tools_called) or "-",
            str(r.duration_ms),
            r.notes,
        ]
        for r in rows
    ]
    widths = [max(len(h), *(len(row[i]) for row in body)) if body else len(h)
              for i, h in enumerate(headers)]
    sep = "+".join("-" * (w + 2) for w in widths)
    sep = f"+{sep}+"

    def _line(cells: list[str]) -> str:
        return "| " + " | ".join(c.ljust(widths[i]) for i, c in enumerate(cells)) + " |"

    out = [sep, _line(headers), sep]
    out.extend(_line(row) for row in body)
    out.append(sep)
    return "\n".join(out)


# ---- driver ----

async def run_one(
    scenario: Scenario,
    db,
    *,
    model: str | None = None,
    tenant_id: str | None = None,
    member_id: str | None = None,
) -> ScenarioResult:
    """Execute a scenario's turns against the live agent.

    The turns are sent to the AG-UI endpoint the frontend uses, so the
    routing, the tool scoping and the prompt are the production ones.
    The tool trace is checked against the scenario's expectations — a
    turn that only *describes* the tool does not pass.
    """
    from scripts.scenario_runner import run_scenario

    outcome = await run_scenario(
        scenario,
        db,
        model=model,
        tenant_id=tenant_id,
        member_id=member_id,
    )

    for index, turn in enumerate(outcome.turns):
        print(f"\n[{scenario.id}] turn {index + 1}/{len(scenario.turns)}")
        print(f"  USER: {turn.user_msg[:200]}")
        print(f"  AGENT: {turn.text[:240]}")
        print(f"  TOOLS: {', '.join(turn.tools) or '-'}")
        print(f"  TIME: {turn.duration_s:.2f}s")
        if turn.error:
            print(f"  ERROR: {turn.error}")

    if outcome.failures:
        note = " | ".join(
            f"{f.kind}:{f.tool}: turn{f.turn_index}" for f in outcome.failures
        )
        return ScenarioResult(
            id=scenario.id, status="fail",
            turns=len(scenario.turns),
            tools_called=outcome.tools_called,
            notes=note[:240],
        )

    errored = [t for t in outcome.turns if t.error]
    if errored:
        return ScenarioResult(
            id=scenario.id, status="error",
            turns=len(scenario.turns),
            tools_called=outcome.tools_called,
            notes=(errored[0].error or "")[:240],
        )

    return ScenarioResult(
        id=scenario.id, status="pass",
        turns=len(scenario.turns),
        tools_called=outcome.tools_called,
        notes="",
    )


# ---- orchestration ----

def _sidecar_path(base: Path | None) -> Path:
    if base is not None:
        return base
    tmp = Path(__file__).resolve().parent.parent / ".tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    return tmp / f"sim-{stamp}.json"


def _filter_scenarios(scenarios: list[Scenario], needle: str) -> list[Scenario]:
    if not needle:
        return scenarios
    return [s for s in scenarios if needle in s.id]


async def _run_all(args: argparse.Namespace) -> tuple[list[ScenarioResult], int]:
    """Inner async that runs scenarios and collects results.

    Returns (results, exit_code_hint). Caller prints + writes sidecar.
    """
    from courtpay_agents.database import async_session_maker  # local: import only when needed

    rc_hint = 0
    results: list[ScenarioResult] = []

    files = sorted(args.scenarios_dir.glob("*.json"))
    try:
        scenarios = load_scenarios(files)
    except SchemaError as exc:
        print(f"FATAL: scenario schema invalid: {exc}", file=sys.stderr)
        return [], 2
    scenarios = _filter_scenarios(scenarios, args.filter)

    if args.dry_run:
        for s in scenarios:
            results.append(ScenarioResult(
                id=s.id, status="dry-run",
                turns=len(s.turns), tools_called=[],
                duration_ms=0, notes="dry-run only",
            ))
        return results, 0

    from scripts.scenario_seed import cleanup_scenario_tenant, seed_scenario_tenant

    # A fresh tenant per run, seeded with the fixture the scenarios
    # assume (members, an open expense, a pending transfer). Running the
    # scenarios against the shared dev tenant made them depend on
    # whatever data happened to be there.
    try:
        seed = await seed_scenario_tenant()
    except Exception as exc:  # noqa: BLE001
        print(f"FATAL seed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return [], 2
    tenant_id, member_id = seed.tenant_id, seed.member_id

    async with async_session_maker() as db:
        prefix = "sim"
        try:
            for s in scenarios:
                t0 = time.monotonic()
                try:
                    result = await run_one(
                        s, db,
                        model=s.model or args.model,
                        tenant_id=tenant_id,
                        member_id=member_id,
                    )
                except SetupError:
                    return [], 2
                except Exception as exc:  # noqa: BLE001
                    result = ScenarioResult(
                        id=s.id, status="error",
                        turns=len(s.turns), tools_called=[],
                        duration_ms=int((time.monotonic() - t0) * 1000),
                        notes=f"{type(exc).__name__}: {exc}",
                    )
                result.duration_ms = int((time.monotonic() - t0) * 1000)
                results.append(result)
                if result.status != "pass":
                    rc_hint = 1
        finally:
            try:
                await cleanup_scenario_tenant(seed)
            except Exception:  # noqa: BLE001
                pass

    return results, rc_hint


def run_cli(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    results, rc = asyncio.run(_run_all(args))
    if results:
        print(format_table(results))
    sidecar = _sidecar_path(args.sidecar)
    sidecar.write_text(
        json.dumps(
            {
                "filter": args.filter,
                "model": args.model,
                "results": [asdict(r) for r in results],
                "summary": {
                    "total": len(results),
                    "passed": sum(1 for r in results if r.status == "pass"),
                    "failed": sum(1 for r in results if r.status == "fail"),
                },
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"Sidecar: {sidecar}")
    return rc


if __name__ == "__main__":
    sys.exit(run_cli())
