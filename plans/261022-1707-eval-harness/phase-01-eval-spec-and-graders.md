---
title: "Phase 01 — The eval format and the graders"
status: done
---

# Phase 01 — The eval format and the graders

## Context

The first harness knew one thing: "this tool was called". It could not
tell a flake from a regression, it could not say what the assistant
*said*, and it had no idea which part of the product an eval covered —
so the corpus silently had holes.

## Requirements

- One file format for both the old scenarios and the new evals.
- Expectations on the tool calls, the arguments, the answer and the
  latency.
- Three graders: deterministic, model rubric, human review.
- Every eval declares a dimension and a severity, so a broken blocker
  does not look like a broken nicety.

## Files

| File | Change |
|------|--------|
| `agents/harness/spec.py` | the eval format: `Eval` / `Turn`, the 12 dimensions, the severities, the graders, `load_evals`, `find_eval_files` |
| `agents/harness/graders.py` | `Failure`, `Verdict`, `Trial`, `code_grade`, `model_grade`, `human_grade`, `grade`, and the shared `check_expectations` |
| `agents/harness/rules.py` | the static check of the skill rules against the tool catalogue |
| `agents/app/agent/tools/mcp_catalog.py` | `available_tool_schemas()` — the parameter names of every tool the server offers |
| `agents/scripts/scenario_runner.py` | now a compatibility layer over the harness; the old names still work |
| `agents/tests/test_harness_spec.py` | the format and its validation |
| `agents/tests/test_harness_graders.py` | every assertion kind |
| `agents/tests/test_harness_rules.py` | the rules check, including the shipped rules against the shipped tools |

## The eval format

```json
{
  "id": "settle_confirm",
  "description": "batch settlement, then confirm",
  "model": "gpt-4o-mini",
  "dimension": "business-logic",
  "severity": "blocker",
  "act_as": "owner",
  "setup": [{"tool": "settle_tenant"}],
  "turns": [
    {
      "user_msg": "ok xác nhận batch đó",
      "must_call": ["confirm_settlement"],
      "forbid": ["list_settlements"],
      "answer_must_contain": ["xác nhận"],
      "max_seconds": 20
    }
  ]
}
```

- `must_call` — these tools have to be called (aggregated over the eval).
- `must_call_any` — at least one of them (for "both are correct").
- `forbid` — per turn, strictly.
- `must_have_args` — the arguments of a call.
- `answer_must_contain` / `answer_must_not_contain` — case-insensitive.
- `max_seconds` — the latency budget of a turn.
- `delay_seconds` — wait before the turn (the timing dimension).
- `setup` — MCP calls that prepare the group before the eval runs.
- `act_as` — `owner` (default) or `member` (a non-admin with a login).

## Validation

- `cd agents && uv run pytest tests/test_harness_spec.py tests/test_harness_graders.py tests/test_harness_rules.py`
- The old suite (`tests/test_scenario_runner.py`) still passes against the
  new module: the scenario runner is a shim, so the two halves cannot
  drift.

## Risk / rollback

The old entry points (`load_scenarios`, `assert_trace`, `run_scenario`)
still work, so the old runner can be kept until the harness has proven
itself.
