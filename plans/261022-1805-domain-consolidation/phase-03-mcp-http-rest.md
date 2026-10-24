---
title: "Phase 03 — MCP drops its ORM"
status: pending
---

# Phase 03 — MCP drops its ORM

## Context

After phase 02 the money tools go over HTTP; the remaining ones (events,
notes, notifications, reports, recurring, activity, share-token) still read
and write the database through MCP's copy of the ORM. That copy is the
drift source: `mcp/app/models/tenant_member.py` has 7 columns where backend
has 12.

This phase ports the rest and then deletes the ORM, the repositories and
the duplicated balance calculation from MCP. MCP becomes a pure adapter: it
holds no schema and no business rules.

## Requirements

- Every remaining tool goes over HTTP.
- `mcp/app/models/`, `mcp/app/repositories/`, `mcp/app/services/` are
  deleted. MCP has no `Base`, no `mapped_column`, no `select(`.
- MCP no longer needs `DATABASE_URL`, `asyncpg` or `sqlalchemy` — its
  `pyproject.toml` drops them, and its compose service stops depending on
  `db`.
- `mcp/app/middleware.py` keeps the API-key check and the tenant/member
  headers, but the membership re-validation that it does against the
  database is dropped — backend now does it.
- The `get_chat_history` phantom disappears: it is listed in
  `agents/app/agent/routing.py`'s `READ_ONLY_TOOLS` and in the prompt, but
  no such tool exists on either side. Either implement it against the
  backend agent-sessions route or remove it from the list and the prompt.
- The 10 tools that no skill exposes are either exposed by a skill or
  removed, so the catalogue and the skills agree.

## Files

| File | Change |
|------|--------|
| `mcp/app/tools/event_tools.py` | HTTP: list / create / vote / close-voting / convert / share-token |
| `mcp/app/tools/note_tools.py` | HTTP: list / add / delete |
| `mcp/app/tools/notification_tools.py` | HTTP: list / mark read / mark all read |
| `mcp/app/tools/report_tools.py` | HTTP: summary / monthly / debts |
| `mcp/app/tools/recurring_tools.py` | HTTP: CRUD / toggle / execute |
| `mcp/app/tools/activity_tools.py` | HTTP: activity log |
| `mcp/app/main.py` | last `get_db()` uses removed; `get_db` helper deleted |
| `mcp/app/middleware.py` | DB membership check removed |
| `mcp/app/models/` | **deleted** (14 files) |
| `mcp/app/repositories/` | **deleted** (9 files) |
| `mcp/app/services/` | **deleted** (2 files) |
| `mcp/pyproject.toml` | drop `sqlalchemy`, `asyncpg` |
| `mcp/Dockerfile` | no longer needs DB access |
| `docker-compose.yml` | mcp service: drop the `db` dependency |
| `agents/app/agent/routing.py` | `READ_ONLY_TOOLS` reconciled with the real catalogue |
| `agents/app/agent/prompts.py` | the `get_chat_history` reference resolved |
| `agents/app/agent/skills/module-*/SKILL.md` | any tool-list change reflected |
| `mcp/tests/*` | rewritten against the stubbed backend |

## Steps

1. Port the remaining read-only groups first (reports, activity,
   notifications, notes) — the cheapest ones to verify.
2. Port the write groups (events, recurring, share-token).
3. Reconcile the tool catalogue with the skills: drop the phantom, decide
   the 10 unreachable tools (expose or delete), update `READ_ONLY_TOOLS`
   and the prompt.
4. Delete the ORM, the repositories, the duplicated balance service, the DB
   dependency from `pyproject.toml` / `Dockerfile` / compose.
5. Drop MCP's `DATABASE_URL` from its environment and prove the service
   still boots and serves tools.

## Validation

- `cd mcp && uv run pytest` — green with no DB fixtures.
- `grep -rn "sqlalchemy\|mapped_column\|select(" mcp/app` — no hits.
- `docker compose up -d mcp` with no `DATABASE_URL` — boots, `/health`
  answers, `list_tools` returns the catalogue.
- The 30-scenario suite: no verdict changes vs the phase-02 baseline.
- `sentrux check .` — the deleted packages were inside `mcp/app`, which
  the rules file constrains; no violation.

## Risk / rollback

- Deleting the ORM is irreversible within a phase; mitigation: the ported
  groups are green and the whole suite passes before the delete.
- The MCP service no longer needs the DB — a compose change, so check the
  dev and prod compose files both still start.
