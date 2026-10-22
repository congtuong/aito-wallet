---
title: "Phase 02 — The runner, the baseline and the report"
status: done
---

# Phase 02 — The runner, the baseline and the report

## Context

A run has to say more than "16 of 30 passed". It has to name what
regressed, what is flaky, and what the corpus does not cover yet.

## Requirements

- Every trial starts from a freshly seeded group, because a trial
  mutates it.
- More than one trial per eval: pass@k and pass^k, and a verdict of
  `flaky` when the trials disagree.
- A baseline is a file; the diff against it names the regressions.
- The report shows the coverage of the 12 dimensions.

## Files

| File | Change |
|------|--------|
| `agents/harness/driver.py` | drives one turn over the real AG-UI endpoint; captures the tool names, the tool arguments, the answer and the latency; sends the image parts when an eval has images |
| `agents/harness/runner.py` | the trial loop, the aggregation, `pass` / `flaky` / `fail` / `needs_review` / `error` |
| `agents/harness/baseline.py` | `snapshot`, `save`, `load`, `compare` — regressions, fixes, flaky, new, removed |
| `agents/harness/report.py` | the markdown report, the JSON summary, the coverage table |
| `agents/scripts/run_harness.py` | the CLI: `list`, `run`, `compare`, `coverage`, `check-rules` |
| `agents/scripts/scenario_seed.py` | the fixture: the members, the open expense, the transfers — and a non-admin member with a login, so the authorization evals have somebody to act as |
| `agents/tests/test_harness_baseline.py` | the diff |

## The CLI

```bash
uv run python scripts/run_harness.py list
uv run python scripts/run_harness.py coverage
uv run python scripts/run_harness.py run --filter settle --trials 2
uv run python scripts/run_harness.py run --save current
uv run python scripts/run_harness.py compare current
uv run python scripts/run_harness.py check-rules
```

`run` writes the report to `agents/.tmp/harness/<name>.md` and the
summary to `<name>.json`; `last.json` is the run `compare` reads.

## Validation

- `cd agents && uv run pytest tests/test_harness_baseline.py`
- The rules check runs against the live MCP catalogue and is green.

## Risk / rollback

The runner talks to the live stack, so it needs the dev stack up. A
run of 30 evals costs a few minutes; `--filter` and `--trials` keep it
short while iterating.
