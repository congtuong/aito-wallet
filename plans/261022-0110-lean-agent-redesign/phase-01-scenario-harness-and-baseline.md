---
title: "Phase 01 — Scenario harness and baseline"
status: done
---

# Phase 01 — Scenario harness and baseline

## Context

The scenario files under `agents/scenarios/` existed but nothing ran them:
`agents/scripts/scenario_runner.py::run_scenario` raised
`NotImplementedError`. Without an executable harness there was no way to
tell "the assistant got slower" from "the assistant got dumber", and no
regression net for the redesign.

## Requirements

- The runner must drive the **real** agent path (AG-UI HTTP endpoint), not a
  mocked agent.
- Each scenario turn must be able to assert: which tools were called, and
  roughly how long the turn took.
- The harness must seed its own tenant/members/expenses so runs are
  repeatable and isolated from the dev database.

## Files

| File | Change |
|------|--------|
| `agents/scripts/scenario_seed.py` | new — seeds tenant, owner, members, one expense and one transfer into the dev DB |
| `agents/scripts/scenario_runner.py` | `run_scenario` now performs a real AG-UI POST and parses the SSE event stream (`TOOL_CALL_START.toolCallName`, `TEXT_MESSAGE_CONTENT`, `RUN_ERROR`) |
| `agents/scripts/simulate_user_cases.py` | `run_one` rewritten on top of the runner; CLI reports pass/fail per turn |
| `agents/scripts/measure_latency.py` | new — per-turn latency measurement |
| `agents/scripts/measure_chat_latency.py` | new — end-to-end chat latency incl. agent build + MCP connect |

## Steps

1. Write the seeder first (dialect-aware UUID binding — SQLite in the
   offline test suite, Postgres on the dev stack).
2. Replace the `NotImplementedError` body of `run_scenario` with a real
   HTTP call to `/agui` and an SSE parser.
3. Add the latency probes.
4. Record the baseline.

## Validation

- `cd agents && uv run pytest tests/test_scenario_runner.py tests/test_simulate_cli.py`
- Baseline on the live stack before the redesign:
  **8.9s / 13.2s per turn**, ~5 LLM round trips per turn, 56 tool schemas
  in every request (~28.5k chars ≈ 7.1k tokens).

## Risk / rollback

The seeder writes into the dev database. Tenants are prefixed `Sim %` so
they can be identified and removed later. The harness is a script, not
service code — rollback is deleting the script.
