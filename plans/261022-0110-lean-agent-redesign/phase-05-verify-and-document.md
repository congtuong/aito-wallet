---
title: "Phase 05 — Verify and document"
status: done
---

# Phase 05 — Verify and document

## Context

The redesign is only worth anything if it is measurable and repeatable.
This phase closes the loop: run the scenarios, measure the latency, and
write down what still fails and why.

## Requirements

- The scenario suite must run against the live stack and report per
  scenario.
- The latency before/after must be measured with the same tool.
- Every remaining failure must be classified: a real defect, a stale
  expectation, or a harness limitation.

## Files

| File | Change |
|------|--------|
| `agents/scripts/measure_chat_latency.py` | end-to-end latency through the real AG-UI endpoint |
| `agents/scripts/measure_latency.py` | per-turn latency |
| `agents/scripts/simulate_user_cases.py` | scenario runner CLI, sidecar JSON in `agents/.tmp/` |
| `plans/reports/261022-lean-agent-redesign-report.md` | the report |

## Steps

1. Run the scenarios against the dev stack.
2. Measure the latency before/after.
3. Classify every failure.
4. Update `DEVELOPMENT.md` and `agents/AGENTS.md`.

## Validation

- `cd agents && uv run pytest` — the agent suite stays green.
- `cd agents && uv run python scripts/simulate_user_cases.py` — the
  scenario report.

## Risk / rollback

The harness writes into the dev database and cleans up after itself; the
cleanup only knows the tables the agents service owns, so the leftover
rows of other services are reported, not deleted.
