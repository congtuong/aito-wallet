# Backend

FastAPI service under `backend/courtpay/`, plus `e2e/` (live-stack suite) and
`migrations/` (Alembic history).

## Layout

- `courtpay/main.py` mounts every router. **A route that is not mounted here
  does not exist** — this file is the router surface.
- `courtpay/services/<domain>/` — business logic, one package per domain
  (`auth`, `members`, `tenants`, `cash_outs`, `payments`, `settlements`,
  `transfers`, `events`, `notifications`, `recurring`, `reporting`,
  `bank_configs`, `debt_calculation`).
- `courtpay/models/`, `schemas/`, `routers/`, `shared/` — ORM, request/response
  contracts, thin HTTP routers, cross-cutting helpers.
- `courtpay/tasks/` — ARQ worker settings and crons (notification outbox every
  5s, recurring expenses hourly, token cleanup).
- `migrations/versions/` — the revision chain; `scripts/setup_db.py` is the
  fresh-database bootstrap (create tables from models, stamp head, then apply
  the PostgreSQL-only objects).

## Request and transaction rules

- Thin routers, rich services: routers validate and delegate; domain rules live
  in `services/`.
- `get_db` owns one transaction per request: commit on success, rollback on
  error, then run post-commit tasks. A service must not commit mid-request.
- Auth dependencies resolve the actor from the JWT (verified email) or, for the
  portal, the member session. `get_verified_tenant_member` is the gate for
  stateful writes; read paths use `get_tenant_member`.
- Tenant scoping comes from the validated member context. A row from another
  tenant is a 404, never a filtered 200.
- Response envelope: `/api` JSON is `{ok, data}` or
  `{ok:false, error:{code,message,fields}}`; MCP has its own `{success,…}`
  envelope (see [agents-mcp.md](agents-mcp.md)).

## Auth boundary

- Real users: JWT over `users`; `email_verified_at` required for writes.
- Ghosts: `tenant_members.user_id IS NULL`, PIN login on the share portal;
  never receive app-session powers beyond the portal scope.
- PIN changes/resets bump `auth_version`, invalidating outstanding member
  sessions. PINs and codes are stored hashed and shown once.

## Background work

- Redis is the ARQ broker plus rate-limit/cache/denylist storage.
- The notification worker is the only sender of Telegram/email; the API only
  enqueues rows in the same transaction as the business event. Details:
  [../domain/notifications.md](../domain/notifications.md).

## Tests

- Offline suite: `cd backend && uv run pytest` (`pytest.ini` sets `testpaths=tests`).
- Live stack: `cd backend && uv run pytest e2e -q` with compose up.
- Schema/rules regressions live next to the domain: `tests/test_events.py`,
  `test_security_hardening.py`, `test_notification_*.py`.
