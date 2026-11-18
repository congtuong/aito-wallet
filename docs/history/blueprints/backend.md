# backend

> Historical snapshot. Authority: `docs/architecture/backend.md`.

## Overview

The FastAPI backend for CourtPay. It owns authentication, tenant and member
management, ghost-member access, expenses, payments, settlements, recurring
flows, notifications, reports, bank configuration, and the agent-session
API surfaces. The stack is async SQLAlchemy over PostgreSQL, JWT auth,
Alembic migrations, an ARQ worker on Redis for the background jobs, and a
domain-oriented service layout under `courtpay/services/`.

The package is `courtpay/` (the application), plus `e2e/` (the live-stack
end-to-end suite) and `migrations/` (the Alembic history). `tests/` holds
the pytest suite and is out of this contract's scope.

## Interface

### Local symbols

- `run_tests.py` — a script that runs `python3 -m pytest tests/ -v --tb=short` in a subprocess, prints the subprocess's stdout (and its stderr only when the run fails), and exits with the subprocess's return code.

### Subdirectories

- `courtpay`: [./courtpay/EGM.md](./courtpay/EGM.md) - The application package: configuration, database wiring, ORM models, Pydantic schemas, routers, the domain services, the shared infrastructure and the background tasks.
- `e2e`: [./e2e/EGM.md](./e2e/EGM.md) - The live-stack end-to-end suite: real HTTP against a running dev stack, with direct Postgres seeding and cleanup. Its human-maintained guide is [./e2e/README.md](./e2e/README.md).
- `migrations`: [./migrations/EGM.md](./migrations/EGM.md) - The Alembic environment (`env.py`), the shared schema-introspection helpers, and the numbered revision chain in `versions/`.
- `scripts`: [./scripts/EGM.md](./scripts/EGM.md) - Operational scripts: the database bring-up (`setup_db.py`), the demo seed (`seed_ghost_test.py`), and the container entrypoint.

## Invariants

- **The API is the source of truth for the router surface.**
  `courtpay/main.py` mounts every router explicitly; a route that is not
  mounted there does not exist.
- **The app creates its tables on startup** via the lifespan handler
  (`Base.metadata.create_all`), while production schema changes belong to
  Alembic in `migrations/`.
- **The default pytest run is offline.** `pytest.ini` sets
  `testpaths = tests`; the live-stack suite under `e2e/` is invoked
  explicitly with `uv run pytest e2e -q`.
- **The backend serves both public ghost routes and authenticated app
  routes**, so the auth boundary is a first-class concern of every domain.
- **Multi-tenancy is enforced by dependency, not by ad-hoc checks.** Every
  tenant-scoped domain row carries a `tenant_id`, and every lookup is scoped
  to it. A record from another tenant is not found rather than served. The
  account-level tables (`users`, `user_api_keys`,
  `password_reset_tokens`) are keyed by `user_id` and are deliberately not
  tenant-scoped — one user may belong to several tenants — and child rows
  (`cash_out_line_items`, `cash_out_line_splits`, `cash_out_notes`,
  `event_votes`) inherit their tenant through their parent.
- **Auth has two paths that meet at the member row.** A real user
  authenticates with a JWT over a `users` row; a *ghost* member
  (`tenant_members.user_id IS NULL`) authenticates with a six-digit PIN.
  Both resolve to the same `TenantMember` the domain code works with.
- **Ghost access is the weakest credential, so it carries the strictest
  limits.** The PIN login is rate limited per `(member, ip)`, per member
  (lockout), and per tenant (guess budget).
- **Thin routers, rich services.** Business rules live in
  `courtpay/services/`; the routers validate and delegate.
- **One transaction per request.** `get_db` owns the commit and the
  rollback; post-commit tasks (email dispatch, cache writes) run only after
  a successful commit.
- **Phone numbers are stored canonically.** Every writer normalizes to
  E.164 at the boundary, and the database enforces it with a `CHECK`
  constraint.
- **Plaintext secrets are shown once and never stored.** PINs, verification
  codes and reset tokens are returned to the caller once and persisted only
  as hashes.
- **The application never calls a payment provider.** The VietQR payload is
  built locally; the bank webhook is the only inbound call.

## Side Effects

- **PostgreSQL** — every domain table, plus `activity_logs` audit rows.
- **Redis** — the JWT refresh-token denylist, the ghost-login rate-limit
  windows and lockout counter, the tenant-join limiter and the
  debt-summary cache. It is also the ARQ broker. The registration
  send/resend limiter is *not* Redis-backed: it is process-local
  (see `courtpay/middleware/EGM.md`).
- **SMTP** — the verification-code, password-reset and PIN-change emails.
- **Telegram Bot API** — the notification channel for member-facing
  messages.
- **Google OAuth** — the `id_token` exchange over HTTPS.
- **The filesystem** — the Alembic revision chain and the `.env` file. The
  application log is not a file, but note that the dev-only
  `EMAIL_LOG_CODES` switch writes verification codes to the log
  (`logger.info`), not to stdout.
- `run_tests.py` spawns a `pytest` subprocess.

## Verification

- Run: `cd backend && uv run pytest`
- Live-stack suite (needs the dev stack up): `cd backend && uv run pytest e2e -q`
