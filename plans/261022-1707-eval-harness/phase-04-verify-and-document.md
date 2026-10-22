---
title: "Phase 04 — Verify and document"
status: done
---

# Phase 04 — Verify and document

## Context

A harness nobody runs is a document. The harness has to be cheap to
run, honest about what it finds, and documented well enough that the
next change to the assistant starts with a run instead of a guess.

## Requirements

- One command for the whole corpus, and a short one for a slice.
- The report goes where the other reports go.
- The rules check runs in the same breath as the behaviour run.

## Files

| File | Change |
|------|--------|
| `agents/README.md` | the harness section: the corpus, the CLI, the graders |
| `DEVELOPMENT.md` | the harness commands in the testing guidance |
| `plans/reports/agent-261022-1707-eval-harness.md` | the report: what the harness found, what it fixed, what is still open |

## Steps

1. Run the whole corpus against the live stack.
2. Run the rules check.
3. Fix what the harness found — the rules first, then the expectations.
4. Save the accepted run as the baseline, so the next change has
   something to be compared against.
5. Write the report.

## Validation

- `cd agents && uv run pytest` — the whole agent suite green.
- `uv run python scripts/run_harness.py run` — the corpus run.
- `uv run python scripts/run_harness.py check-rules` — 0 issues.

## Risk / rollback

The baseline is a file in `agents/harness-baselines/`; deleting it just
means the next run has nothing to compare against.
