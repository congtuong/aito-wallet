---
title: "Phase 05 — Package namespaces, sentrux rules, CI gate"
status: in-progress
---

# Phase 05 — Package namespaces, sentrux rules, CI gate

## What landed

The **package rename** — the phase's main event — is done:

| Before | After |
|---|---|
| `backend/app/` | `backend/courtpay/` |
| `mcp/app/` | `mcp/courtpay_mcp/` |
| `agents/app/` | `agents/courtpay_agents/` |

`app.models.tenant_member` was three different files with three
different column sets; now each service's model lives under a name that
cannot be confused with another's. 275 files moved, import lines
rewritten, plus the `pyproject.toml` wheel package, three Dockerfiles'
`uvicorn` entrypoints, and the three compose files' `arq` worker
command.

The rules file now covers the renamed paths (12 rules) and adds the
cross-service boundary: neither `courtpay_mcp` nor `courtpay_agents` may
import `courtpay` — they are HTTP clients, not sibling packages.

**Repo score: 5078 → 5505** (CLI, `git ls-files` scope, stable across
runs). Per service: backend 5230 → 5998, mcp 6834, agents 5416.

Two things that moved the number, and one that did not:

1. **The real cycle was in the backend models.** `CashOutLineSplit`
   and `Transfer` reference each other, and each imported the other
   under `TYPE_CHECKING` — a genuine import cycle that a type checker
   follows. Both relationship targets are now strings
   (`relationship("Transfer", ...)`), which SQLAlchemy resolves from the
   registry at mapper setup. Repo cycle count 2 → 1.
2. **`models/__init__.py` was a hub.** Each service's models package
   re-exported its classes, so every model import went through the
   package — and the package imported its own submodules, which import
   back into the package. The classes now stay in their own modules;
   the composition root (`main.py`) imports the model *modules* to
   register their tables. Backend: 5230 → 5998.
3. **The `agents` "cycle" is a measurement artifact, not code.** The
   remaining repo cycle comes from sentrux's resolver suffix-matching
   the third-party `agno.models.openai.chat` and `agno.tools.telegram`
   onto this repo's own `agents/courtpay_agents/routers/chat.py` and
   `routers/telegram.py`. Verified three ways: renaming those two repo
   files makes the cycle disappear and the score jump to 6251; a real
   cycle injected deliberately is still detected; and a static analysis
   of the agents tree finds **no** module-level import cycle. Renaming
   them would move the number without improving the code, so it was not
   done.

### A latent bug the rename exposed

The backend's `alembic/` directory shadowed the installed `alembic`
package: with the project root on `sys.path`, `import alembic` resolved
to the local directory, so every migration's `from alembic import op`
failed and `alembic upgrade` could not run at all. It never surfaced
because the dev database was already stamped at revision 037 and the
upgrade path was never taken.

The directory is now `migrations/` — the standard alembic convention —
and `script_location` points at it explicitly. The container now logs
`Alembic upgrade complete.` on every start, so the path is exercised
rather than assumed.

## Context

All three Python services use the top-level package name `app`. At repo
scope that means `app.models.tenant_member` is **three different files**
with three different column sets, `app.config` is three different config
modules, `app.database` is three different engines. 26 module names collide
and 40 files are absorbed into shared nodes — which is why the repo-level
sentrux score (5058) reads worse than every individual service
(5250–6834), and why `grep app.models` is ambiguous for a human or an
agent.

Phases 01–03 remove MCP's copy, so by this point the collision is
backend-vs-agents. Renaming the packages makes it impossible, makes the
measurement honest, and lets the rules file say what it means.

This phase is last on purpose: it rewrites import lines in
`agents/app/agent/**`, which is exactly where the in-flight eval-harness
work lives.

## Requirements

- Each service gets a distinct top-level package:
  `backend/courtpay/`, `mcp/courtpay_mcp/`, `agents/courtpay_agents/`.
  Names are unambiguous at a glance and cannot collide with a future
  third-party package.
- `agents/app/models/` keeps only the tables agents owns
  (`agent_sessions`, `telegram_links`, `telegram_link_tokens`,
  `user_api_keys`, `execution_traces`, `proposed_mutations`,
  `user_skill_profiles`, `tenant_telegram_groups`). The tables backend owns
  (`tenant_members`, `transfers`, `settlement_batches`, `events`,
  `cash_outs`, `users`, `tenants`, `bank_configs`) are read through
  backend's API, or the read is small enough to justify a local read-only
  model — but there must be one owner per table and one alembic.
- A committed `.sentrux/rules.toml` encodes the boundaries:
  - `max_cycles = 0`
  - layers: `models` → `services` → `routers` → `app`
  - boundary: `routers` must not import another router's internals
  - boundary: `services` must not import `routers`
  - boundary: `mcp` must not import `backend`
  - `no_god_files` for the services, once the split has landed

  Phase 01 wrote a **preliminary** rules file that encodes the layering
  the codebase already follows (routers → services → shared → models →
  utils) and passes today. This phase rewrites it against the final
  layout: the package renames change the paths, `max_cycles` goes to 0,
  and the mcp/frontend/agents layers are added.
- `sentrux gate` runs in CI against a committed baseline, so an
  architectural regression fails the build instead of silently degrading.

## Files

| File | Change |
|------|--------|
| `backend/app/**` → `backend/courtpay/**` | package rename; `from app.` → `from courtpay.` |
| `mcp/app/**` → `mcp/courtpay_mcp/**` | same |
| `agents/app/**` → `agents/courtpay_agents/**` | same; `agents/cortexmem` keeps its own name |
| `backend/alembic/**` → `backend/migrations/**` | the local `alembic/` dir shadowed the installed `alembic` package, so migrations could not run |
| `backend/alembic.ini` | `script_location` points at `migrations/` |
| `backend/scripts/setup_db.py` | runs `alembic -c alembic.ini` |
| `backend/pyproject.toml`, `mcp/pyproject.toml`, `agents/pyproject.toml` | package name / module paths |
| `backend/Dockerfile`, `mcp/Dockerfile`, `agents/Dockerfile` | `uvicorn courtpay.main:app` etc. |
| `docker-compose.yml`, `docker-compose.dev.yml`, `docker-compose.prod.yml` | command overrides if any |
| `.github/workflows/*.yml` | `pytest` paths + the new sentrux gate step — **not done** (the workflow is commented out) |
| `.sentrux/rules.toml` | rewritten against the final layout (phase 01 wrote the preliminary version) |
| `.sentrux/baseline.json` | **not done** — phase 05 still owns the committed baseline + CI gate |
| `.pre-commit-config.yaml` | `sentrux check` as a local hook — **not done** |
| `AGENTS.md`, `backend/courtpay/AGENTS.md`, `backend/courtpay/models/AGENTS.md`, `docs/feature/*.md`, `PLAN.md` | path references updated |

## Steps

1. `agents/app/models/` first: drop the tables backend owns, and fix the
   readers. Every read of a backend-owned table from agents becomes either
   a backend API call or a local read-only model with the columns actually
   read. The `telegram_bot/manual_commands.py` net-settlement code — a
   third copy of backend's algorithm — is deleted in favour of the backend
   route. — **not done**; the models still duplicate backend's tables, and
   that is where the remaining agents score is.
2. Rename `backend/app` → `backend/courtpay`; then `mcp/app` →
   `mcp/courtpay_mcp`; then `agents/app` → `agents/courtpay_agents`. One
   service per commit, each with its suite green. — **done**
3. Write `.sentrux/rules.toml` against the final layout and make
   `sentrux check .` pass. — **done** (12 rules, all pass)
4. Save the baseline (`sentrux gate --save .`), commit it, and wire
   `sentrux gate` into CI next to the existing test job. — **not done**

## Validation — done for what landed

- `cd backend && uv run pytest` — **564 passed**
- `cd mcp && uv run pytest` — **123 passed**
- `cd agents && uv run pytest` — **364 passed**
- `cd frontend && bun test` — **374 passed**
- `sentrux check .` — exit 0, 12 rules checked
- `docker compose up -d` — backend, agents, mcp, db, redis, qdrant, frontend,
  nginx all up; the backend logs `Alembic upgrade complete.` then
  `Application startup complete.`
- Live API through nginx: the service-auth path still answers
  `GET /api/tenants/{id}/members/resolve` → `200`.

## Risk / rollback

- The rename is mechanical but wide (185 files). Mitigation: one service per
  commit, each suite green, `git mv` keeps history.
- It collides with in-flight work in `agents/app/agent/**`. Mitigation:
  this phase runs after that work lands; if it has not landed, do backend
  and mcp now and defer the agents rename.
- Dropping the duplicated agents models is the risky part — mitigation:
  the telegram paths get scenario coverage before the delete.
