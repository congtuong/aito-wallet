<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# Backend

## Purpose
FastAPI (Python 3.13) backend for the Badminton Fee Management application. Provides a REST API for managing badminton group expenses, payments, cash outs, transfers, and member balances. Uses async SQLAlchemy with PostgreSQL, Alembic migrations, JWT authentication, and a DDD (Domain-Driven Design) architecture organized by bounded contexts. Multi-tenant: all data is scoped by `tenant_id`. All monetary values are VND integers.

## Key Files
| File | Description |
|------|-------------|
| `pyproject.toml` | Project metadata and dependencies (fastapi, sqlalchemy[asyncio], asyncpg, alembic, PyJWT, passlib[bcrypt], pydantic-settings, httpx, bcrypt) |
| `Dockerfile` | Python 3.13 image with uv package manager |
| `alembic.ini` | Alembic configuration pointing to `app.database` |
| `.env.example` | Environment template: DATABASE_URL, JWT_SECRET, CORS_ORIGINS |
| `uv.lock` | Lockfile for uv dependency manager |

## Subdirectories
| Directory | Purpose |
|-----------|---------|
| `app/` | Application source code (FastAPI app, models, routers, schemas, services, auth, shared utilities) |
| `tests/` | Test suite (pytest-asyncio with SQLite in-memory, 26 test files) |
| `alembic/` | Database migration scripts (standard Alembic, no AGENTS.md needed) |

## For AI Agents

### Working In This Directory
- Run `uv sync` to install dependencies (uv is the package manager, not pip).
- Run `uv run pytest` to execute the full test suite.
- Run `uv run uvicorn app.main:app --reload` to start the dev server.
- Migrations: `alembic revision --autogenerate -m "desc"` and `alembic upgrade head`.
- All monetary values are VND integers (no float/Decimal). Keep this convention.
- The app uses `lifespan` context manager to auto-create tables on startup (dev mode).

### Testing Requirements
- Tests use `pytest-asyncio` with in-memory SQLite (via aiosqlite).
- `conftest.py` monkey-patches settings and replaces PostgreSQL-specific types (UUID, JSONB) for SQLite compatibility.
- Run full suite: `uv run pytest` from this directory.
- Run with coverage: `uv run pytest --cov=app --cov-report=term-missing`.

### Common Patterns
- **DDD by domain**: Services are organized into domain folders under `app/services/{domain}/`, each containing `service.py` and optional `protocols.py` with `typing.Protocol` interfaces.
- **Strategy pattern**: Used for split calculations (`SplitStrategy`), payment parsing (`PaymentParser`), and notification channels (`NotificationChannel`).
- **Repository pattern**: `SQLAlchemyRepository` in `app/shared/repository.py` provides generic CRUD; services compose it for domain operations.
- **Multi-tenancy**: Every model has `tenant_id`; every router extracts it via path or dependency. Use `get_tenant_member` dependency to enforce membership.
- **Activity logging**: All mutating service operations call `log_activity()` from `app/shared/activity.py`.

## Dependencies

### Internal
- `app/` — All application source code
- `tests/` — Test suite

### External
- fastapi, uvicorn[standard]
- sqlalchemy[asyncio], asyncpg, alembic
- pydantic-settings, python-dotenv
- PyJWT, passlib[bcrypt], bcrypt
- python-multipart, email-validator, httpx

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
