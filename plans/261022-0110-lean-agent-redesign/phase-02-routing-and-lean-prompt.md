---
title: "Phase 02 — Routing in code and the lean prompt"
status: done
---

# Phase 02 — Routing in code and the lean prompt

## Context

Measured evidence, same model, same question ("liệt kê thành viên"):

- lean prompt → `list_members` called (1.87s)
- production `SYSTEM_PROMPT` → *"Mình chưa truy xuất được danh sách thành viên"*, **no tool call** (3.45s)

So the prompt — not the model — was the cause of "it is not smart". The
prompt also asked the model to classify the intent, write a task plan and
follow a skill tool, which is what produced the extra LLM round trips.

## Requirements

- Intent routing happens in code, deterministically.
- The system prompt says: act → call a tool → answer. No reporting, no
  asking the user for IDs the system already knows.
- One LLM round trip per turn (plus one tool round trip).

## Files

| File | Change |
|------|--------|
| `agents/app/agent/routing.py` | **new** — `MODULE_KEYWORDS`, `READ_ONLY_TOOLS` (18 tools), `normalize()` (NFD, strips diacritics, maps `đ`→`d`), `score_modules()`, `route_message()`, `is_continuation()`, `module_tools()` / `module_rules()` read from the skill files' frontmatter |
| `agents/app/agent/prompts.py` | `SYSTEM_PROMPT` rewritten (lean, act-first); `build_system_prompt(module_rules)` injects the routed module's rules via `__MODULE_RULES__` replacement — **not** `str.format` (JSON braces in the examples would break it) |
| `agents/app/agent/factory.py` | `create_agent(..., route=None, user_message=None)`; `MCPTools(..., include_tools=...)`; `learning=False`, `enable_session_summaries=False`, `num_history_runs=6`, `debug_mode=False`; skills removed from the agent |
| `agents/app/agent/agui_factory.py` | `_latest_user_message(run_input)`; route computed after session resolution; `_LAST_MODULE` sticky module for confirmation turns; cache key includes the module; debug logs `AGUI route:` / `AGUI exposed tools` |
| `agents/app/agent/execution/loop.py` | planner LLM call removed; `SystemMessage(id=..., role="system", content=...)` — `ag_ui.core.types.Message` is a discriminated **Union** alias and cannot be instantiated (`TypeError: Cannot instantiate typing.Union`), which had been crashing every turn that carried a memory block |
| `agents/app/agent/execution/reflection.py` | reflection runs in the background (`_reflect_in_background` / `_reflect`) and returns the `Task`; `llm_extract=llm_extractor.extract_semantic` |
| `agents/tests/test_routing.py` | **new** — 30 tests over routing, diacritics, continuation detection, module tool isolation |

## Steps

1. Write `routing.py` + its tests (keyword table, diacritic folding,
   position-first ranking so "chuyển event thành expense" routes to the
   event module).
2. Replace the prompt; keep the universal policy (recovery-first, no
   repeated failures, never ask for Tenant/Member ID).
3. Drop the planner call and the skill round trip from `loop.py`.
4. Move reflection off the critical path.

## Validation

- `cd agents && uv run pytest tests/test_routing.py tests/test_agent_factory.py tests/test_execution_loop.py`
- The prompt contains no `{...}` placeholders, no "phân loại ý định", no
  `task_plan` (asserted in `tests/test_agent_factory.py`).

## Risk / rollback

A phrasing the keyword table misses falls back to the read-only tool set —
the assistant can still look facts up instead of claiming it cannot.
Rollback: restore the previous prompt and re-enable the planner.
