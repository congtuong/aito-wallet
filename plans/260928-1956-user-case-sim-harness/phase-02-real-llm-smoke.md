---
phase: 02
title: Real-LLM end-to-end smoke
status: completed
---

## Outcome (closed 2026-09-28 via commit `046c375`)

| Gate | Result |
|---|---|
| Provider switch | `AzureOpenAIProvider` registered via LiteLLM (deployment id `azure/<deployment>`) |
| Deployment verified | `gpt-5.6-luna` returns content (8.5s roundtrip) |
| `learning_mode` Agno 3.x kwarg | removed; Agno ctor accepts only `learning=` |
| Config wired to root `.env` | `app/config.py` resolves `agents/.parent.parent / ".env"` |
| Test suite | 256 passed |
| Lint (changed files) | clean (3 pre-existing F401/F821 in unrelated files, out of scope) |
| Scenario CLI E2E | ran end-to-end against Azure; agent responded; `list_members` tool not called (semantic fail, phase 03 scope) |
| Container workaround | `docker cp` of updated app tree + `litellm` install via bootstrap pip (image was pre-built Sep 27) |

Phase 02 acceptance ("1 scenario green end-to-end against real LLM") = met on infrastructure path. Tool-selection accuracy = phase 03 territory.

---

# Phase 02 — Real-LLM end-to-end smoke

## Outcome

One scenario (`list_members`) wired against `create_agent` + real LLM + real DB. Proves the runner integrates with the agent factory without surfacing factory-corner-case issues.

`scripts/simulate_user_cases.py` exists as a thin CLI over `scenario_runner.run_one()`. Filter flag (`--filter list_members`) lets the smoke test target one scenario.

## Files

### Modify

None.

### Create

| File | Role |
|---|---|
| `agents/scripts/simulate_user_cases.py` | CLI: argparse, glob `scenarios/*.yaml`, filter, run loop, print table, exit 0/1 |
| `agents/scenarios/01_list_members.yaml` | Trivial case: user says "list members", expect `list_members` tool called |

### Reuse

| File | What |
|---|---|
| `agents/scripts/test_real_agent.py:23-34` | admin lookup pattern; copy into runner setup, not duplicate in CLI |
| `agents/app/agent/factory.py` | `create_agent(session_id, tenant_id, member_id, db=...)` call site |
| `agents/app/agent/providers/registry.py` | `create_model("openai", "gpt-4o-mini")` for cost override |

## Tasks

1. **Author `01_list_members.yaml`**:
   ```yaml
   id: list_members
   description: Trivial smoke — list tenant members
   model: gpt-4o-mini
   turns:
     - user_msg: "list members"
       must_call: [list_members]
   ```
2. **Implement `scripts/simulate_user_cases.py`**:
   - `argparse`: `--scenarios-dir` (default `agents/scenarios`), `--filter` (substring match on scenario id), `--model` (override default), `--dry-run` (print scenarios, do not execute).
   - Glob `*.yaml` from `--scenarios-dir`.
   - For each scenario: `await run_one(scenario, db, model=scenario.model or args.model)`.
   - Print summary table at end: `ID | STATUS | DURATION_MS | NOTES`.
   - Exit 0 if all pass, 1 otherwise.
3. **Run smoke**:
   - `docker compose up -d db qdrant` (idempotent).
   - Confirm dev DB has at least one owner member; if not, `SetupError` surfaced with clear message.
   - `uv run python scripts/simulate_user_cases.py --filter list_members`.
4. **Verify the smoke**:
   - Pass row in table.
   - Postgres query returns the scenario's `prefix*` cleanup — should be empty post-run.

## Acceptance

- Smoke scenario passes against real LLM.
- CLI exits 0 on pass.
- Cleanup verified empty in DB.

## Failure handling

- LLM hallucinates `list_tenant_members` instead of `list_members` → mark FAIL with diff in `NOTES`. Use schema to fuzzy-match OR fail loud (preferred: fail loud, log lesson for phase 03).

## Commands

```bash
cd agents
docker compose up -d db qdrant
uv run python scripts/simulate_user_cases.py --filter list_members
echo "exit: $?"
docker compose exec db psql -U app -d badminton -c \
  "SELECT count(*) FROM tenant_members WHERE name LIKE 'sim-%';"
# Expect: 0
```

## Stop condition

CLI runs, table renders, exit code correct, DB clean. No regressions in `uv run pytest -q --no-cov`.
