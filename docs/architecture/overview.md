# Architecture Overview

CourtPay is a multi-tenant badminton-group finance app: shared expenses,
member balances, payments/transfers, settlements, events, recurring costs,
share-link onboarding, notifications, and an AI assistant.

## Services

| Service | Owns | Runtime |
|---|---|---|
| `backend/` | REST API, schema + migrations, ledger rules, notification outbox | FastAPI, async SQLAlchemy, PostgreSQL, Redis/ARQ worker |
| `frontend/` | App Router UI (signed-in app, auth, share portal) | Next.js 16 / React 19 / Bun |
| `mcp/` | MCP server exposing ~56 tools to the assistant | Starlette + FastMCP, shares the DB schema, not the code |
| `agents/` | Assistant runtime: routing, skills, Telegram bot, AGUI streaming | Python, calls the MCP server over HTTP |

`nginx/` fronts the stack; compose files are the only place the services are
wired together. The root workspace is not an application — each service owns
its manifest and verification command.

## Boundaries

- **One schema, three code owners.** The backend owns tables and Alembic
  migrations. MCP reads/writes the same tables through its own ORM; `mcp/` and
  `agents/` never import `backend/`. A schema change lands in
  `backend/migrations/` first.
- **Frontend talks only to the backend API** through `frontend/lib/api`; the
  assistant reaches data only through MCP tools.
- **Tenant isolation is enforced server-side** from the validated session or
  request context. No endpoint or tool accepts a tenant id from the caller.
- **Two auth kinds meet at `tenant_members`:** a real `User` (JWT) and a ghost
  member (`user_id IS NULL`, six-digit PIN, portal only).
- **Money is integer VND.** Balances are derived from the transfer ledger and
  recomputed, never incremented in place.

## Deployable surfaces

- Public: share portal `/t/{tenant}/share`, PIN login, action links
  `/act/{token}`, bank webhook.
- Signed-in app: `/t/{tenant}/…` under the `(app)` route group.
- Assistant: `/api/agents/…` on the backend, `/mcp` on the MCP server.

## Verification

- `cd backend && uv run pytest` (offline; `uv run pytest e2e -q` for the live stack)
- `cd frontend && bun test` (plus `bun run lint`, `bun run build`)
- `cd mcp && uv run pytest`
- `cd agents && uv run pytest`

## Where to go next

- Request lifecycle and service layout: [backend.md](backend.md)
- UI tree and shared layer: [frontend.md](frontend.md)
- Assistant boundary and tool contract: [agents-mcp.md](agents-mcp.md)
- Tables and migration order: [data-model.md](data-model.md)
- Business rules: [../domain/](../domain/)
