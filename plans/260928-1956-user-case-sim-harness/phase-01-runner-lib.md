---
phase: 01
title: Runner library + schema
status: pending
---

# Phase 01 — Runner library + schema

## Outcome

`agents/scripts/scenario_runner.py` plus `agents/tests/test_scenario_runner.py`. Mechanics exercised with mocked LLM. Schema validator loads YAML without invoking agent.

No real LLM, no real DB. Pure logic. TDD: tests written first, confirm they fail for right reason, then implement.

## Files

### Modify

None.

### Create

| File | Role |
|---|---|
| `agents/scripts/scenario_runner.py` | Library: schema, load, setup, run, assert, cleanup, dataclasses |
| `agents/tests/test_scenario_runner.py` | TDD unit tests covering: schema validation, must-call match, must-not-call match, ordering constraint, multi-turn accumulator, prefix cleanup, missing-tenant fail-fast |
| `agents/tests/test_scenarios_schema.py` | Loads `agents/scenarios/*.yaml`, asserts schema (placeholder scenarios in this phase; phase 03 replaces) |

### Reuse

| File | What |
|---|---|
| `agents/tests/conftest.py` | `event_loop` fixture, `db_session` fixture (if present) |

## Tasks

1. **Author failing tests** in `tests/test_scenario_runner.py`:
   - `test_schema_valid_minimal_yaml`: one-turn scenario, must-call exactly one tool.
   - `test_schema_rejects_missing_user_msg`: omits `user_msg`, expect `ValidationError`.
   - `test_assert_must_call_matched`: tool list contains expected name → pass.
   - `test_assert_must_call_missing`: tool list missing required name → fail with diff string.
   - `test_assert_forbid_called`: tool list contains forbidden name → fail.
   - `test_assert_ordering_broken`: required tool appears after wrong one → fail.
   - `test_multi_turn_accumulates_tools`: turn 1 calls A, turn 2 calls B; runner accumulates into one trace.
   - `test_cleanup_prefix_filters_to_scenario_only`: cleanup only removes entities whose name starts with scenario prefix.
   - `test_setup_fails_without_admin_member`: pre-condition `select(admin)` returns None → `SetupError` raised with helpful message.
   - `test_run_with_mock_agent_returns_trace`: full happy path against stub that returns canned `agent.arun` tool list.
2. **Implement `scenario_runner.py`**:
   - `Scenario` dataclass: `id`, `description`, `turns: list[Turn]`.
   - `Turn` dataclass: `user_msg`, `images: list[str] | None`, `must_call: list[str]`, `must_call_in_order: bool`, `forbid: list[str]`, `must_have_args: dict[str, dict]`.
   - `load_scenarios(paths: list[Path]) -> list[Scenario]` — YAML reader. Use PyYAML.
   - `setup_tenant(db) -> tuple[tenant_id, member_id, prefix]` — find admin owner; raise `SetupError("no owner in db; seed one first")` if missing; generate `prefix = f"sim-{uuid.uuid4().hex[:8]}"`.
   - `run_scenario(scenario, agent_factory, db) -> Trace` — execute turns sequentially with single `create_agent(...)` then `agent.arun(stream=False)`. If multi-turn, pass prior messages via `agent.aget_session` or reconstruct via `prepare_chat_run`.
   - `assert_trace(trace, scenario) -> list[AssertionFailure]` — pure function over (trace, scenario).
   - `cleanup(db, prefix) -> None` — `delete where name LIKE '{prefix}%'` for members, expenses, votes, events.
   - Top-level `run_one(scenario, db, model) -> ScenarioResult` — calls setup+run+assert+cleanup, returns pass/fail result. NEVER swallows exceptions.
3. **Schema validator** in `tests/test_scenarios_schema.py`:
   - Iterate `agents/scenarios/*.yaml` (place 2 placeholder files in this phase).
   - Each must parse to `Scenario` dataclass without `ValidationError`.
4. **Lint clean**:
   - `ruff check scripts/scenario_runner.py tests/test_scenario_runner.py tests/test_scenarios_schema.py`.
5. **Type stub** for `result.tools[].tool_name` if missing — Agno 3.x may not type it. Use `getattr(t, "tool_name", "?")` defensively.

## Acceptance

- `uv run pytest tests/test_scenario_runner.py tests/test_scenarios_schema.py -v --no-cov` → all pass.
- `ruff check` clean on new files.
- Schema rejects malformed YAML with clear error.
- Order constraint catches wrong-sequence calls.
- Cleanup query targets only `prefix*` entities.

## Failure handling

- Test fails on schema: implement dataclass validation in `Scenario`, not runtime check.
- Test fails on cleanup: print SQL before execution; use parameterized query (NOT f-string for user-controlled names — prefix is server-generated, allowed).

## Commands

```bash
cd agents
ruff check scripts/scenario_runner.py tests/test_scenario_runner.py tests/test_scenarios_schema.py
uv run pytest tests/test_scenario_runner.py tests/test_scenarios_schema.py -v --no-cov
```

## Stop condition

All unit tests green, schema validator loads placeholder YAML, runner mechanics provable without real infra.
