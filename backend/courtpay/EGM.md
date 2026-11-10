# courtpay

## Overview

The FastAPI application package: configuration, database wiring, the
cross-cutting auth dependencies, the ORM models, the Pydantic schemas, the
routers, the domain services and the shared infrastructure. It serves both
the public *ghost* routes (PIN-only members entering through a group's
shared link) and the authenticated app routes.

## Interface

### `config.py`

- `Settings(BaseSettings)` — environment-backed configuration: `DATABASE_URL`, `JWT_SECRET`, `REFRESH_JWT_SECRET`, `JWT_ALGORITHM`, `JWT_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_MINUTES`, `GHOST_JWT_EXPIRE_MINUTES`, `CORS_ORIGINS`, `TELEGRAM_BOT_TOKEN`, `FRONTEND_URL`, `SERVICE_API_KEY`, `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` / `GOOGLE_REDIRECT_URI`, `REDIS_HOST` / `REDIS_PORT`, `EMAIL_ENABLED` / `EMAIL_FROM`, `TRUSTED_PROXY_CIDRS`, `EMAIL_LOG_CODES`, the `SMTP_*` settings, and `RESET_PASSWORD_TOKEN_EXPIRE_MINUTES`. Reads `.env`; `extra="ignore"`.
- `settings` — the module-level singleton.

### `database.py`

- `engine` — the async SQLAlchemy engine built from `settings.DATABASE_URL`.
- `async_session` — the `async_sessionmaker` (`AsyncSession`, `expire_on_commit=False`).
- `get_db()` — the FastAPI DB dependency. Commits after a successful yield, rolls back on any exception, and runs the post-commit tasks queued in `session.info["post_commit_tasks"]` *after* the commit.
- `PostCommitTask` — `Callable[[], Awaitable[None]]`.

### `dependencies.py`

- `requires_verified_email(current_user)` — the email-verification gate for write endpoints. Raises 403 `email_not_verified` when the caller has not completed the 6-digit code flow.
- `get_verified_tenant_member(tenant_id, request, credentials, db)` — the combined verified-email + tenant-membership dependency. Service auth is checked first, then the JWT path.
- `optional_security` — the optional bearer-credential dependency used by the paths that accept an absent credential.

### `main.py`

- `app` — the `FastAPI` instance (`title="Badminton Fee Management"`, `version="0.1.0"`) with the CORS middleware and every router mounted.
- `lifespan(application)` — the startup/shutdown context manager. Creates the tables from `Base.metadata` on startup.
- `GET /health` — returns `{"status": "ok"}`.

### Subdirectories

| Subdirectory | Contract | Role |
|---|---|---|
| `auth` | [./auth/EGM.md](./auth/EGM.md) | Password hashing, JWT minting/verification, the refresh-token denylist. |
| `middleware` | [./middleware/EGM.md](./middleware/EGM.md) | The process-local sliding-window rate limiter used by registration. |
| `models` | [./models/EGM.md](./models/EGM.md) | The SQLAlchemy ORM layer — one module per bounded concern. |
| `routers` | [./routers/EGM.md](./routers/EGM.md) | The auth routers that have no domain service yet. |
| `schemas` | [./schemas/EGM.md](./schemas/EGM.md) | The Pydantic request/response contracts. |
| `services` | [./services/EGM.md](./services/EGM.md) | The domain layer — one subpackage per bounded context. |
| `shared` | [./shared/EGM.md](./shared/EGM.md) | Repository, auth dependencies, service auth, client IP, audit log, SMTP, HTTP errors, time helpers. |
| `tasks` | [./tasks/EGM.md](./tasks/EGM.md) | The ARQ worker, the task-queue abstraction, the recurring runner. |
| `utils` | [./utils/EGM.md](./utils/EGM.md) | Phone normalization to E.164. |

## Invariants

- **The process refuses to boot without its secrets.** `JWT_SECRET`,
  `REFRESH_JWT_SECRET` (each at least 32 characters) and `CORS_ORIGINS`
  have no defaults; a missing or too-short value raises `SystemExit` with
  the list of offending variable names rather than signing tokens with a
  publicly known value.
- **`CORS_ORIGINS` is required at boot** so a missing or wildcard config
  cannot silently leak in production.
- **The app creates its tables on startup.** The lifespan handler runs
  `Base.metadata.create_all` — convenient for local/dev startup, while
  production schema changes still belong to Alembic (see
  `../migrations/EGM.md`).
- **`main.py` is the source of truth for the live router surface.** The
  routers are mounted explicitly there: auth, webhooks, payments, tenants,
  member archive, members, cash-outs, bank configs, the bank list,
  transfers, settlements, notifications, activity, notes, recurring,
  reports, agents, events and the iCal feed.
- **The CORS middleware allows credentials** and takes its origins from
  `settings.CORS_ORIGINS`.
- **The models package does not re-export the model classes.** It imports
  every model *module* so the tables register with `Base.metadata`, and
  exports only `Base` and `BaseMixin`.
- **`get_db` owns the transaction.** No route or service commits on its
  own; the post-commit tasks run only after a successful commit.

## Side Effects

- Opens a PostgreSQL connection pool on import (`create_async_engine`).
- Creates every table on startup (`Base.metadata.create_all`).
- Reads the environment and `.env` at import time; a missing required
  variable terminates the process.
- The middleware layer and every request-scoped dependency may touch the
  database, the Redis cache and the SMTP server — see the linked contracts.

## Verification

- Run: `cd backend && uv run pytest`
