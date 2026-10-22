---
phase: 04
title: Report + cleanup + exit code
status: pending
---

# Phase 04 — Report + cleanup + exit code

## Outcome

`simulate_user_cases.py` produces a polished final report with per-scenario rows, aggregate stats, and a JSON sidecar for downstream regression diffs. DB clean verified post-run. Exit code honored.

## Files

### Modify

| File | Change |
|---|---|
| `agents/scripts/simulate_user_cases.py` | Add report table formatter, JSON writer, cleanup verification step |
| `agents/scripts/scenario_runner.py` | Add `trace.tools_count()` helper, ensure `cleanup()` always runs (try/finally pattern) |

### Create

| File | Role |
|---|---|
| `agents/docs/eval/sim-runner.md` | Operator-facing doc: how to run, interpret, extend scenarios |

## Tasks

1. **`cleanup` always runs**: wrap `run_scenario` body in `try/finally` so DB cleanup executes even if `arun` raises. Use `try: ... finally: await cleanup(db, prefix)`.
2. **Cleanup verification step**: at end of CLI, query `SELECT count(*) FROM tenant_members WHERE name LIKE 'sim-%'` (and similar for expenses/events/votes). Print `cleanup ok` or warn with leftover names.
3. **Final table columns**: `ID | STATUS | TURNS | TOOLS_CALLED | DURATION_MS | NOTES`. ANSI color: green pass, red fail.
4. **JSON sidecar** at `agents/.tmp/sim-{YYYYMMDD-HHMM}.json`:
   ```json
   {
     "run_at": "2026-09-28T...",
     "model": "gpt-4o-mini",
     "scenarios": [
       {"id": "...", "status": "pass", "duration_ms": 4200,
        "tools_called": ["list_members"], "turns": 1,
        "failures": []}
     ],
     "summary": {"total": 20, "passed": 17, "failed": 3}
   }
   ```
5. **Documentation** in `agents/docs/eval/sim-runner.md`:
   - How to add a new scenario (YAML shape + minimal example).
   - How to run subset (`--filter list`, `--id settle`).
   - How to read failures (NOTES column + JSON sidecar).
   - Cost estimate: ~20 scenarios × ~5s × gpt-4o-mini ≈ $0.10 per full run.
6. **Lint + type-check**:
   - `ruff check scripts/ tests/`.
   - `mypy scripts/scenario_runner.py scripts/simulate_user_cases.py` (if mypy configured; otherwise skip).
7. **Full run smoke**:
   - From `agents/`: `uv run python scripts/simulate_user_cases.py --filter all`.
   - Confirm: table renders, JSON sidecar written, exit 0 if all pass, 1 if any fail.
   - Confirm: DB rows with `sim-%` prefix = 0 post-run.

## Acceptance

- Tooling is operator-friendly: runs a single command, prints clear status, exit code is honest.
- No leftover DB entities after run (verified via SQL count).
- JSON sidecar valid + parseable.
- Doc explains how to extend.

## Failure handling

- Cleanup itself fails → runner logs warning, still exits with scenario pass/fail status. Cleanup failure is a category separate from agent failure.
- LLM rate-limit → runner retries once with exponential backoff; if second attempt fails, mark scenario TRANSIENT (not FAIL) so re-running is meaningful.

## Commands

```bash
cd agents
uv run python scripts/simulate_user_cases.py --filter all
echo "exit: $?"  # 0 if all pass, 1 if any fail

# Cleanup verification
docker compose exec db psql -U app -d badminton -c \
  "SELECT count(*) FROM tenant_members WHERE name LIKE 'sim-%';"   # expect 0
docker compose exec db psql -U app -d badminton -c \
  "SELECT count(*) FROM expenses WHERE description LIKE 'sim-%';"   # expect 0
docker compose exec db psql -U app -d badminton -c \
  "SELECT count(*) FROM events WHERE title LIKE 'sim-%';"           # expect 0

# JSON sidecar
ls -la agents/.tmp/sim-*.json
uv run python -c "import json; json.load(open(sorted(__import__('glob').glob('agents/.tmp/sim-*.json'))[-1]))"
```

## Stop condition

Operator can run one command, get a clear pass/fail table + JSON + exit code. No leftover writes.
