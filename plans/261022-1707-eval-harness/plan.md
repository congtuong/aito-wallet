---
title: "Eval harness — a real regression net for the assistant"
description: "Turn the ad-hoc scenario runner into a formal eval harness: richer assertions, code/model/human graders, pass@k and pass^k, a baseline for regression diffs, dimension coverage, and a report."
type: feature
priority: P1
effort: 6h
status: in_progress
created: 2026-10-22
branch: main
tags: [agent, eval, harness, regression]
---

# Eval harness

## Outcome

One command runs every assistant behaviour we care about against the live
stack, grades it, compares it with the last accepted run, and prints what
regressed — with a corpus that covers the failure dimensions we have not
tested yet (guests, hostile input, empty state, aborted flows, auth
boundaries, data integrity).

Today `scripts/simulate_user_cases.py` gives one number (16/30 → 20/30)
and a table. It cannot tell a flake from a regression, it only knows
"this tool was called", and 6 of its 30 scenarios disagree with the
product rules.

## Reference patterns

Taken from the installed harness skills:

- `everything-claude-code:eval-harness` — capability vs regression evals,
  three grader types (code / model / human), pass@k and pass^k, a
  baseline to diff against.
- `ak:scenario` — the 12 decomposition dimensions (user types, input
  extremes, timing, scale, state transitions, environment, error
  cascades, authorization, data integrity, integration, compliance,
  business logic) used as the coverage taxonomy.

## Phases

| Phase | File | Scope |
|-------|------|-------|
| 01 | [phase-01-eval-spec-and-graders.md](./phase-01-eval-spec-and-graders.md) | the eval file format (dimensions, severities, answer assertions, latency budget) and the three graders |
| 02 | [phase-02-runner-baseline-report.md](./phase-02-runner-baseline-report.md) | k-trial runner, pass@k / pass^k, baseline snapshot and diff, report |
| 03 | [phase-03-corpus-coverage.md](./phase-03-corpus-coverage.md) | close the coverage gaps across the 12 dimensions; fix the scenarios that contradict the rules |
| 04 | [phase-04-verify-and-document.md](./phase-04-verify-and-document.md) | run it, fix what it finds, document it |

Report: [plans/reports/agent-261022-1707-eval-harness.md](../reports/agent-261022-1707-eval-harness.md)

## Decisions (taken)

- **Extend the existing corpus, do not fork it.** The 30 scenario files
  stay in `agents/scenarios/`; the harness reads them through a richer
  schema so the existing tests keep working.
- **Code grader first.** Tool calls and answers are deterministic
  assertions; a model grader is opt-in per eval, and a human grader
  only flags a result for review.
- **Baseline is a file, not a service.** A JSON snapshot per run, and a
  diff against the accepted one.

## Non-goals

- No new product features for the assistant.
- No change to the MCP service or the backend API.
- No CI wiring (the harness needs the live stack).

## Acceptance criteria

| Criterion | Evidence |
|-----------|----------|
| One command runs the whole corpus and grades it | `scripts/harness.py run` |
| Assertions cover the answer, not only the tool calls | `answer_must_contain` graded in a failing eval |
| A repeat run says "flaky", not "failed" | two trials of one eval disagree → flaky |
| A regression against the baseline is named | `scripts/harness.py compare` output |
| The corpus covers the 12 dimensions | coverage table in the report |
| The 6 scenarios that contradict the rules are fixed | the suite is green against the rules |

## Risks

- A model grader adds latency and cost → opt-in per eval, off by default.
- pass@k over k trials multiplies the run time → k defaults to 1, and the
  report names the evals worth retrying.
