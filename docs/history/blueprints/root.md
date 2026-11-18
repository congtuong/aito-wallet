# CourtPay Blueprint

> Historical snapshot. Authority: `docs/architecture/overview.md`.

## System Overview

CourtPay is a multi-tenant badminton group finance application: expenses, member
balances, payments, transfers, settlements, recurring costs, share-link
onboarding, notifications, and AI-assisted workflows.

The system is three deployable services that share one PostgreSQL schema but no
code:

| Service | Contract | What it owns |
|---|---|---|
| `backend/` | [./backend/EGM.md](./backend/EGM.md) | The FastAPI REST API — authentication, tenants and members, the group's shared link and its PIN portal, expenses, payments, settlements, recurring flows, notifications, reporting, bank configuration, and the agent-session surfaces. Async SQLAlchemy over PostgreSQL, JWT auth, Alembic migrations, and an ARQ worker on Redis. |
| `frontend/` | [./frontend/EGM.md](./frontend/EGM.md) | The Next.js 16 / React 19 single-page application — the App Router tree, the feature component tree, and the shared layer (HTTP client, types, contexts, locale engine, motion tokens, design-system primitives). |
| `mcp/` | [./mcp/EGM.md](./mcp/EGM.md) | The MCP server — a Starlette app wrapping a FastMCP server, exposing 56 court-management tools to an LLM agent. Deliberately isolated from the backend: it shares the schema, not the code, so a prompt-injected agent reaches nothing the server does not explicitly implement. |

Around them sits the operational layer: the compose files that run the stack
(dev, e2e, prod), the nginx image that fronts it, the CI workflows, and the
repository's agent guidance.

## Local Interface & Invariants

- `main.py` — the workspace placeholder entry point (`Hello from
  badminton-management!`). The runnable entry points are the service images.
- `pyproject.toml` — the uv workspace root. It declares the `mcp` member and
  carries no runtime dependencies of its own.
- `docker-compose.yml`, `docker-compose.dev.yml`, `docker-compose.prod.yml`,
  `docker-compose.e2e.yml` — the stack definitions. The dev file runs the
  services against a local Postgres and Redis; the e2e overlay republishes the
  database on a second host port and turns on `EMAIL_LOG_CODES` so the
  end-to-end suite can read the verification codes out of the logs; the prod
  file is the deployed topology.
- `.pre-commit-config.yaml` — the pre-commit gates: whitespace, end-of-file,
  YAML/JSON/TOML parsing, large-file and secret detection, ruff, bandit, ESLint
  and prettier.
- `.github/workflows/` — the CI workflows.
- `nginx/` — the reverse-proxy image and its configuration.

### Local invariants

- The root workspace is not an application. Nothing runs from it; each service
  owns its own manifest and its own verification command.
- The compose files are the only place the three services are wired together.
  A change to a service's ports or environment belongs in compose, not in the
  service.
- `EMAIL_LOG_CODES` prints live verification codes to stdout. It is for local
  and end-to-end runs only — the codes are credentials.
- Every service keeps its secrets in the environment, never in the source.

## Subdirectories & System Boundaries

- [backend](./backend/EGM.md) — the REST API. Its package `courtpay/` holds the
  configuration, database wiring, ORM models, Pydantic schemas, routers, the
  domain services, the shared infrastructure and the background tasks; `e2e/` is
  the live-stack suite; `migrations/` is the Alembic history.
- [frontend](./frontend/EGM.md) — the web application. `app/` is the App Router
  tree, `components/` the feature component tree, `lib/` the shared layer.
- [mcp](./mcp/EGM.md) — the MCP server, with its tools, models, repositories,
  schemas and services under `courtpay_mcp/`.
- `agents/` — the agent service (not in this bootstrap's scope; see its own
  `README.md`).
- `docs/` — the audit and feature documentation.
- `plans/` — the dated design and implementation plans, one directory per
  effort, with their reports and journals.
- `scripts/` — repository-level operational scripts.
- `nginx/` — the reverse-proxy image.
- `tests/` — repository-level tests outside the three services.

## Global Invariants

- **One schema, three owners of code.** The backend owns the schema and the
  migrations; the MCP server reads and writes the same tables but shares no
  Python with the backend. A schema change lands in `backend/migrations/` first.
- **Money is integer VND everywhere.** No floats, in the backend, the MCP
  tools or the frontend. Balances are derived from the ledger and recomputed,
  never incremented in place.
- **Tenant isolation is enforced in code, never by the client.** No tool or
  endpoint takes a tenant id from an untrusted source: the tenant comes from
  the validated session or request context, and a tenant/member pair is
  accepted only when the member belongs to that tenant.
- **The group's shared link is the onboarding path.** One link per group; the
  member signs in with their phone number and a six-digit PIN. The PIN is the
  member's own credential: the current one is required to change it, and a
  member with an account also confirms by a code emailed to that account.
- **The two session kinds stay distinct.** A normal account session and a guest
  (PIN) session are different things, and the UI must never confuse them.
- **The email verification code authorises one action.** It is consumed by the
  change it authorised, and it expires.
- **The frontend talks to the backend only through `lib/api`.** An ad-hoc
  `fetch` in a page or component is a contract violation.
- **No contract is written from assumption.** Every public symbol named in an
  `EGM.md` is a real export in the directory it describes.
- **Verification is per service.** Each service owns its command; the root has
  none.

## Global Side Effects

- **Database.** All three services read and write the same PostgreSQL
  database. The backend owns the schema; the MCP server mutates the same rows
  the REST API does.
- **Redis.** The backend's ARQ worker, the notification outbox, and the rate
  limiters live here. The frontend and the MCP server do not touch it.
- **Network.** The frontend calls the backend and the agents service. The
  backend dispatches email through the worker and can call the agents service.
- **Browser storage.** The frontend owns the session tokens, the last-visited
  tenant, the pending account-creation claim (which carries the member's phone
  — never in a URL), the Copilot session id and the theme mode.
- **Filesystem.** Alembic writes the schema; the compose stack writes Postgres
  and Redis volumes; the CI workflows publish container images.
- **Telegram.** The Telegram bot and the group-linking tokens bind a chat to a
  tenant.

## System Verification

- Backend: `cd backend && uv run pytest`
- Frontend: `cd frontend && bun test`
- MCP server: `cd mcp && uv run pytest`
- End-to-end (needs the dev stack running):
  `cd backend && uv run pytest e2e`
