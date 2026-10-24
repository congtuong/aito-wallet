---
title: "Phase 06 — Agent-facing docs and the final measurement"
status: pending
---

# Phase 06 — Agent-facing docs and the final measurement

## Context

The repo has 27 `AGENTS.md` files, but they are concentrated in `backend/`
(21) and `frontend/` (8). `agents/` and `mcp/` — the two services an AI
agent is most likely to be asked to change — have **none**. 28 directories
with 6+ source files have no `AGENTS.md`, including `mcp/app/tools`,
`mcp/app/models`, `agents/app/agent`, `agents/app/telegram_bot`,
`frontend/components/finance`, `frontend/components/events`,
`frontend/components/members`, `frontend/lib/hooks`.

A coding agent that lands in `mcp/app/tools` today gets no statement of what
that package is allowed to do, where the business rules live, or which
tests to run. That is the cheapest possible win for the stated goal.

## Requirements

- `AGENTS.md` in `agents/` and `mcp/`, plus the 28 dense dirs that lack one.
- Each file answers the same four questions: what this directory is, which
  files matter, how to verify a change, what the local conventions are.
- Each file states where the domain rules live **now** — after consolidation
  that is `backend/app/services/`, and the agent-facing files say so
  explicitly, so the next agent does not go looking for a second
  implementation.
- The MCP file states the hard rule: `mcp/app/tools/*` may not touch the
  database; it calls backend. That is the boundary phase 05's rules file
  enforces, restated in prose for the agent that reads only this file.
- The docs are generated the same way the existing ones are (same header,
  same sections, `<!-- Parent: ... -->`), so the next regeneration does not
  fight them.

## Files

| File | Change |
|------|--------|
| `agents/AGENTS.md` | **new** — the agents service map |
| `agents/app/AGENTS.md` | **new** |
| `agents/app/agent/AGENTS.md` | **new** |
| `agents/app/agent/execution/AGENTS.md` | **new** |
| `agents/app/telegram_bot/AGENTS.md` | **new** |
| `agents/app/models/AGENTS.md` | **new** — the agent-owned tables |
| `mcp/AGENTS.md` | **new** — the MCP service map |
| `mcp/app/AGENTS.md` | **new** |
| `mcp/app/tools/AGENTS.md` | **new** — the no-database rule |
| `mcp/app/models/AGENTS.md` | **new** (documents that it is gone) or deleted with the package |
| `frontend/components/members/AGENTS.md` | **new** |
| `frontend/components/finance/AGENTS.md` | **new** |
| `frontend/components/events/AGENTS.md` | **new** |
| `frontend/components/transactions/AGENTS.md` | **new** |
| `frontend/lib/hooks/AGENTS.md` | **new** |
| `frontend/lib/i18n/AGENTS.md` | **new** |
| `AGENTS.md` (root) | updated — the architecture map reflects the new ownership |
| `PLAN.md` | updated — services, major domains, API/runtime topology |
| `README.md`, `agents/README.md` | updated where they describe the old topology |
| `plans/reports/agent-261022-1805-domain-consolidation.md` | **new** — the report |

## Steps

1. Write the two service-level files first (`agents/AGENTS.md`,
   `mcp/AGENTS.md`) — they carry the most signal and are the ones an agent
   reads first.
2. The directory files, generated in the same shape as the existing ones so
   a regeneration is idempotent.
3. Update the root `AGENTS.md` and `PLAN.md`: where the domain rules live,
   who owns which tables, how the three services talk to each other.
4. Write the report: the before/after sentrux measurements, the list of
   resolved divergences, and the remaining known gaps.

## Validation

- Every directory with 6+ source files has an `AGENTS.md` — a script
  asserts it.
- Each new file names the test command for its directory.
- `sentrux check .` and `sentrux gate .` still pass.
- The 30-scenario suite still passes.

## Risk / rollback

- Documentation drifts. Mitigation: the `.sentrux/rules.toml` and the CI
  gate enforce the parts that matter, and the docs are regenerated in the
  same shape as the existing ones.
- A wrong statement in an `AGENTS.md` misleads an agent. Mitigation: every
  claim here is a path or a command that is verified in the report.
