---
title: "Phase 03 — Module-scoped MCP tools"
status: done
---

# Phase 03 — Module-scoped MCP tools

## Context

Every turn shipped all 56 MCP tools to the model: ~28.5k characters of
tool schemas, roughly 7.1k tokens, and the model picked the wrong one
often enough to be the visible "not smart" symptom. One stale tool name
(`cancel_event`) was worse than a slowdown: agno refused to connect
("Failed to get tools for MCPTools"), the agent ran with **zero** tools
and answered "I could not look that up".

## Requirements

- Expose only the tools of the routed module.
- The tool list comes from the skill files, so the skills stay the single
  source of truth.
- A name the server does not offer must not kill the tool connection.

## Files

| File | Change |
|------|--------|
| `agents/app/agent/tools/mcp_catalog.py` | **new** — `mcp_session()` (headers on the httpx client, not the transport), `available_tool_names()`, `resolve_tool_list()` |
| `agents/app/agent/factory.py` | `MCPTools(..., include_tools=include_tools or None)` |
| `agents/app/agent/skills/module-*/SKILL.md` | `allowed-tools` frontmatter is the module's tool list; the body is the module's rules |
| `agents/app/agent/routing.py` | `module_tools()` / `module_rules()` read the skill files (`LocalSkills`) |

## Steps

1. Ask the MCP server once per process which tools it has.
2. Intersect the routed module's list with that catalogue; log what does
   not exist instead of failing.
3. Pass the intersection to `MCPTools(include_tools=...)`.

## Validation

- `cd agents && uv run pytest tests/test_mcp_transport.py tests/test_agent_factory.py`
- Tool schemas per turn: 56 → 5–15 (module size).

## Risk / rollback

The catalogue is cached per process; if the server is unreachable the
request is passed through unchanged, so the assistant keeps its tools
instead of going mute. The tenant headers and the tool-result
interception hook are untouched.
