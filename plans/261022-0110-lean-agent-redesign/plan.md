---
title: "Lean Agent Redesign — route in code, act directly, one round trip"
description: "Replace the orchestrator+skills ceremony in the agents service with code-based intent routing, a lean system prompt, module-scoped MCP tools, and a single LLM round trip per turn; wire the memory layer to Azure embeddings via LiteLLM."
type: feature
priority: P1
effort: 8h
status: done
created: 2026-10-22
branch: main
tags: [agent, mcp, latency, routing, memory]
---

# Lean Agent Redesign

## Outcome

One user message → one LLM round trip → a tool call → a correct answer,
in ~2–3s instead of 9–13s, with the assistant reliably calling the right
tool instead of reporting that it "could not retrieve" the data.

## Evidence (measured on the live dev stack, 2026-10-22)

| Finding | Measurement |
|---------|-------------|
| The production system prompt breaks the model's behaviour | same question, same model: minimal prompt → `module-member` (1.87s); production `SYSTEM_PROMPT` → *"Mình chưa truy xuất được danh sách thành viên"*, no tool call (3.45s) |
| The chat crashed on every turn with a stored profile | `agents/app/agent/execution/loop.py:205` instantiated `ag_ui.core.types.Message`, a discriminated **Union** → `TypeError: Cannot instantiate typing.Union` → `RUN_ERROR` |
| ~5 LLM round trips per turn | planner (`generate_task_plan`) + main call → skill tool call → main call + profile extraction + session summary → **8.9s / 13.2s** measured |
| 60 tools in every request | 56 MCP + 4 local = 28,459 chars of tool schemas ≈ **7.1k tokens** per call |
| The memory layer is dead | `get_memory_manager()` / `get_llm_extractor()` return `None` without `OPENAI_API_KEY`; logs show `Recalled from user_profile: None` |
| The prompt advertises memory that never arrives | `SYSTEM_PROMPT` contains literal `{personalized_facts}`, `{similar_episodes}`, `{relevant_skills}` (`agents/app/agent/prompts.py:68-70`) |
| The scenario regression suite was never wired | `agents/scripts/scenario_runner.py::run_scenario` raises `NotImplementedError`; 10 scenario files unused |
| The agents ORM model was out of sync | `agents/app/models/tenant_member.py` had the removed `pin` column → `UndefinedColumnError` on every ORM query (fixed) |

The MCP service itself is healthy: tools answer correctly and fast
(`list_members` returned the right members in the direct run).

## Phases

| Phase | File | Scope |
|-------|------|-------|
| 01 | [phase-01-scenario-harness-and-baseline.md](./phase-01-scenario-harness-and-baseline.md) | wire the scenario runner to the real agent path; baseline pass rate + latency |
| 02 | [phase-02-routing-and-lean-prompt.md](./phase-02-routing-and-lean-prompt.md) | code routing, lean system prompt, module rules injected from the skill files, drop the planner/summary/profile calls |
| 03 | [phase-03-module-scoped-mcp-tools.md](./phase-03-module-scoped-mcp-tools.md) | only the routed module's tools exposed, intersected with the server's catalogue |
| 04 | [phase-04-azure-memory.md](./phase-04-azure-memory.md) | embedder + extractor on Azure via LiteLLM; the profile and the episodes persist |
| 05 | [phase-05-verify-and-document.md](./phase-05-verify-and-document.md) | scenarios green, latency before/after, docs |

Report: [plans/reports/261022-lean-agent-redesign-report.md](../reports/261022-lean-agent-redesign-report.md)

## Decisions (taken)

- **Lean redesign** over patching the orchestrator: the prompt itself is
  what makes the model report instead of act.
- **All four latency cuts**: drop the planner LLM call, drop the skill round
  trip, expose fewer tools per turn, stop the per-turn summary + profile calls.
- **Memory wired with Azure OpenAI via LiteLLM.** The account has a working
  `text-embedding-3-small` deployment (probed: 200, 1536 dimensions).

## Non-goals

- No change to the MCP service's tool semantics or the backend API.
- No new product features for the assistant.
- No change to the frontend chat surface.

## Acceptance criteria

| Criterion | Evidence |
|-----------|----------|
| The 10 agent scenarios pass | `agents/scripts/simulate_user_cases.py` green |
| A member-list question calls `list_members` | scenario 01 + the latency probe |
| One user message = one LLM round trip + one tool round trip | LLM call counter per turn in the harness |
| Turn latency ≤ ~4s | before/after numbers in the report |
| No literal placeholders in the prompt | `SYSTEM_PROMPT` has no `{...}` |
| Memory is live | profile + similar episodes appear in the rendered prompt |
| The existing agent test suite stays green | `cd agents && uv run pytest` |

## Risks

- Keyword routing mis-routes a phrasing the keyword list misses → the
  assistant answers "I can't". Mitigation: a read-only discovery tool set
  is exposed when the router is unsure, and the router's misses are
  recorded for the keyword list to grow.
- A custom MCP client replaces agno's `MCPTools` → the tenant headers and
  the tool-result envelope must keep working. Mitigation: the tool-result
  interception hook stays in place and the scenarios assert tool results.
