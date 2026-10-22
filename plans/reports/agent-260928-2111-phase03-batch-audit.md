---
title: Phase 03 first-batch audit — agent picks text over tools
date: 2026-09-28
phase: 03
scope: harness + scenarios
status: audit captured, no fix yet
---

# Phase 03 First-Batch Audit

**Authored**: 5 scenarios (02-06). Ran against Azure `gpt-5.6-luna` via LiteLLM + the running `agents-1` container + `mcp-1` + `db-1` (all healthy).

## Results

| ID | Status | Turns | Tools called | Duration | Assertion |
|---|---|---|---|---|---|
| list_members | fail | 1 | 0 | 8.4 s | missing_tool:list_members |
| text_bill_create_split | fail | 1 | 0 | 0.8 s | missing_tool:create_expense |
| current_debt | fail | 1 | 0 | 0.8 s | missing_tool:get_debt_pairs |
| settle_confirm | fail | 2 | 0 | 1.3 s | missing_tool:settle_all_debts + missing_tool:confirm_settlement |
| image_bill | fail | 1 | 0 | 0.8 s | missing_tool:create_expense |
| event_check | fail | 1 | 0 | 0.7 s | missing_tool:list_events |

0 / 6 pass. All 6 hits to the LLM, agent returns no tool calls. `settle_confirm`'s 2 turns ran sequentially in 1.3 s — no LLM roundtrip per turn, suggesting a non-stream text return path.

## Skill stack audit (pre-run)

| Skill | On disk | Registered | Tool table in SKILL.md |
|---|---|---|---|
| `courtpay-conductor` | ✅ | ✅ `factory.py:125` | routes only, no tools |
| `member-operations` | ✅ | ✅ | 8 tools incl. `list_members` |
| `cashout-pipeline` | ✅ | ✅ | 6+ tools incl. `create_expense` |
| `debt-settlement-flow` | ✅ | ✅ | 12+ tools incl. `settle_all_debts`, `confirm_settlement` |
| `event-operations` | ❌ | — | — (consequence: `event_check` failure has no skill-driven fix path) |

Skills are present and tool guides exist; the harness isn't structurally broken. Failure is on the model side.

## Likely root causes (in priority)

1. **Conductor + skill content invisible to LLM.** Agno 3.x `Skills(LocalSkills(...))` may not auto-inject SKILL.md into context. The LLM only sees MCP tool schemas in JSON, not the skill's flow guidance. Result: free-form picking, often text-only.
2. **Multi-step orchestration overhead.** System prompt asks the model to: read `task_plan` → invoke `courtpay-conductor` → invoke sub-skill → execute. Combined with 50+ MCP tools, the model decides "too much ceremony, just answer" and returns text without a tool call. Shorter durations on non-financial cases support this.
3. **No `event-operations` skill.** `event_check` had nowhere to route; expected to fail.

## Container workaround notes (this session)

- `agents-1` image is pre-built (Sep 27) — predates `learning_mode` removal + `litellm` dep + root `.env` path change. Worked around via `docker cp app/. scenarios/. scripts/. tests/.`
- `litellm` installed inside container via `python -m ensurepip` then `pip install litellm>=1.103.0` (uv-managed venv has no `pip`)
- Permanent fix = rebuild `agents-1` after Dockerfile includes scenarios + tests scripts as well

## Known harness risks not addressed

- `scripts/simulate_user_cases.py` does NOT pass scenario `images` to the agent — `05_image_bill` was structurally broken (no image bytes reached the LLM). Image scenario failure has multiple causes.
- `scripts/scenario_runner.py` has `run_scenario(scenario, db, ...)` stub that raises `NotImplementedError` — `run_one` in CLI uses `agent.arun` directly. Stubs hide the contract for library users.

## Next session — three concrete probes

1. **Trace one call end-to-end.** Capture what the LLM actually sees (system prompt, tool schemas, message history) and what it returned. Single-shot diagnostic script, ~30 lines. Confirms hypothesis 1 vs 2 vs 3.
2. **Sample multi-turn interaction.** Run `text_bill_create_split` with manual prompt injection that bypasses `prepare_chat_run` to confirm if the run-time path swallows messages.
3. **Author 5 more scenarios.** Once the failure is attributed, scenarios can be authored to drive specific harness fixes (e.g. test "list members Alice" → expect name-search via `list_members(search="Alice")`).

## Out of scope (for this report)

- Dockerfile rebuild for `agents-1`
- `event-operations` SKILL.md creation
- `run_scenario` library stub implementation
- Image-passing through `prepare_chat_run`
