---
title: User-Case Simulation Harness
slug: user-case-sim-harness
date: 2026-09-28
status: draft
mode: fast
---

# User-Case Simulation Harness

## Context

Agent's harness layer not strong enough on real flows. User wants ~20 real-life cases (picture-bill, text-bill, create+split, current-debt, current-receivable, event-check, vote, confirm-settlement, error-recovery) executed end-to-end against real infra, with assertion on tool-call sequence. Goal: surface wrong-tool, missed-tool, wrong-order mistakes deterministically, not by manual probing.

No existing scenarios/ directory. `scripts/test_real_agent.py` is a smoke pattern but lacks multi-turn + assertion + cleanup. `tests/test_execution_e2e.py` mocks the agent and exercises `prepare_agent_run` pending-action flow — the closest reusable shape, but it does not run a real LLM or assert tool-call sequence.

Outcome: a runner that loads YAML scenarios, drives real agent, asserts expected tool sequence per turn, prints pass/fail table, exits 0/1. 20 scenarios authored across the flows user listed. Per-scenario isolation by timestamp-suffixed entity names. Atomic cleanup on exit.

## Outcome

1. `agents/scripts/simulate_user_cases.py` CLI runs N scenarios against real Postgres + Qdrant + LLM. Exit 0 if all pass, 1 otherwise.
2. `agents/scripts/scenario_runner.py` library: setup, run, assert, cleanup, isolated per scenario.
3. `agents/scenarios/*.json` × 20 (one per case). **Note:** session deviated from `.yaml` to `.json` (Python stdlib `json`, no `pyyaml` dep); schema is unchanged.
4. `agents/tests/test_scenario_runner.py` unit tests with mocked LLM prove runner mechanics without hitting real infra.

## Constraints

- Real infra only. Docker compose `db` + `qdrant` up. Reuse `create_agent` factory.
- Cheap model default (`gpt-4o-mini`), overridable via `--model`.
- Per-scenario isolation: timestamp-suffixed entity names on a shared admin tenant (same pattern as `scripts/test_real_agent.py:23-34`).
- Multi-turn scenarios supported (turn list with per-turn assertions).
- Reuse `scripts/test_receipt.png` for picture-bill case.
- Structural assertions only (tool sequence + tool-arg shape). No LLM-as-judge.

## Non-goals

- Web dashboard. CI integration. Regression baseline diff. Cross-tenant matrix. Cross-user scenarios.
- LLM quality scoring. Tool-result correctness (DB writes) — only call sequence.
- Image-mock fallback (only one picture-bill case, uses existing PNG).
- Cortexmem mutation per scenario is incidental (we do not assert on it). Reflection runs as a side effect.

## Trade-offs

**1. Shared admin tenant vs fresh tenant per scenario.** Shared admin + unique suffix ~10× faster. Assumption: dev DB has at least one owner member (true for current env). Fails fast with helpful error otherwise.

**2. Exact tool-list equality vs subset+order.** Subset is tolerant of benign extras (preamble `list_members`). Per-tool ordering constraint for must-call chains (e.g. `create_expense` before `split_bill`). Forbidden-tool set catches hallucinated names.

**3. Single-turn vs multi-turn shape.** Multi-turn needed for confirm-settlement + vote + error-recovery. Shape: scenario = list of turns; each turn = (user_msg, must_call_after, forbid_after). Runner executes turns sequentially, asserts after each.

**4. Assertion arg-shape: ignore vs include.** Some scenarios need to assert `create_expense(total_amount=...)` shape, not just the name. Include optional `must_have_args` field, defaulting to {} (skip).

## Better approaches

None. User asked for an executable simulation harness. No off-shelf alternative fits the project stack (FastAPI + Agno + cortexmem) without equal scaffolding.

## Files

### Create

| File | Role |
|---|---|
| `agents/scripts/simulate_user_cases.py` | CLI: load scenarios, run, print table, exit code |
| `agents/scripts/scenario_runner.py` | Library: setup, run turn, assert trace, cleanup |
| `agents/scenarios/*.yaml` | 20 case definitions (one per file, easier diffing) |
| `agents/tests/test_scenario_runner.py` | Unit tests for runner mechanics (mocked LLM) |
| `agents/tests/test_scenarios_schema.py` | Load every `agents/scenarios/*.yaml`, assert schema validity |

### Modify

None. Greenfield.

### Reuse (no change)

| File | What |
|---|---|
| `agents/app/agent/factory.py` | `create_agent(...)` factory call |
| `agents/scripts/test_real_agent.py:23-34` | admin lookup pattern |
| `agents/scripts/test_receipt.png` | picture-bill input |
| `agents/app/agent/execution/loop.py` | `prepare_chat_run` + arun pattern (already proven) |
| `agents/tests/conftest.py` | event_loop fixture, db session fixture (extend if missing) |

## Phases

| Phase | Outcome |
|---|---|
| [01 — Runner library + schema](./phase-01-runner-lib.md) | `scenario_runner.py` + test suite, mocked LLM, prove mechanics |
| [02 — Real-LLM end-to-end smoke](./phase-02-real-llm-smoke.md) | ✅ 1 scenario wired against real factory + Azure `gpt-5.6-luna` via LiteLLM, green (commit `046c375`) |
| [03 — Twenty scenarios](./phase-03-twenty-scenarios.md) | 20 YAML scenarios, schema-valid, runnable |
| [04 — Report + cleanup + exit code](./phase-04-report-cleanup.md) | CLI tool complete: table + JSON + exit + cleanup verified |

## Verification

Final acceptance — run from `agents/`:

```bash
docker compose up -d db qdrant
uv run pytest tests/test_scenario_runner.py tests/test_scenarios_schema.py -v --no-cov
uv run python scripts/simulate_user_cases.py --filter all
echo "exit code: $?"
```

Expected: all unit tests pass; simulate exits 0; report shows 20/20 rows green or N/20 with diff for failures.

## Rollback

All files are new. Rollback = delete `agents/scripts/simulate_user_cases.py`, `agents/scripts/scenario_runner.py`, `agents/scenarios/`, `agents/tests/test_scenario_runner.py`, `agents/tests/test_scenarios_schema.py`. No schema change, no migrations.

## Out-of-scope follow-ups

- CI integration (run on PR open via workflow)
- Per-scenario JSON output for downstream regression diff
- Cross-tenant scenario matrix
- LLM-as-judge for response-quality scoring
- Cortexmem assertion (verify learned notes appear after each scenario)

## Unresolved questions

1. Confirm `gpt-4o-mini` (or `haiku`) acceptable for sim cost vs determinism.
2. Permission to add 20 YAML files under `agents/scenarios/` (not user-level risk; just confirm scope).
