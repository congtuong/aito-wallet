<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# App (Application Core)

## Purpose
Core application package containing the FastAPI application factory, configuration, database setup, and all domain modules. The app is structured using DDD principles: models define the data layer, schemas handle request/response validation, routers expose HTTP endpoints, services contain business logic, and shared provides cross-cutting infrastructure.

## Key Files
| File | Description |
|------|-------------|
| `main.py` | FastAPI app with lifespan (auto-creates tables), CORS middleware, all 15 routers included, `/health` endpoint |
| `config.py` | `Settings` via pydantic-settings: `DATABASE_URL`, `JWT_SECRET`, `JWT_ALGORITHM` (HS256), `JWT_EXPIRE_MINUTES` (1440), `CORS_ORIGINS` |
| `database.py` | Async SQLAlchemy engine + `async_sessionmaker` with auto-commit/rollback in `get_db()` generator |

## Subdirectories
| Directory | Purpose |
|-----------|---------|
| `models/` | SQLAlchemy ORM models (16 models across 12 files (including agents.py with AI/Telegram models, bank_config.py)) with UUID PKs and `BaseMixin` |
| `routers/` | FastAPI route modules (15 modules — added bank_configs, ghost) exposing REST endpoints under `/api/` |
| `schemas/` | Pydantic v2 models for request/response validation (13 modules — added pagination, bank_config) |
| `services/` | Domain services organized by bounded context (9 domains) — internal additions: notifications/actions.py, payments/bankqr.py |
| `auth/` | JWT token creation/verification and password hashing with bcrypt |
| `shared/` | Cross-cutting: generic repository, FastAPI dependencies, activity logging |

## For AI Agents

### Working In This Directory
- Import order: `app.config` -> `app.database` -> `app.models` -> `app.shared` -> `app.auth` -> `app.services` -> `app.routers`.
- `main.py` imports all models with `from app.models import *` to ensure they register with `Base.metadata` for table creation.
- `database.py` provides `get_db()` as an async generator dependency — routers use `Depends(get_db)`.
- The lifespan handler calls `Base.metadata.create_all` on startup (suitable for dev; Alembic handles production migrations).

### Testing Requirements
- Tests override `get_db` dependency with test session from `conftest.py`.
- All new routers should be included in `main.py` and tested via the `async_client` fixture.

### Common Patterns
- **Router registration**: Create router in `routers/`, import in `main.py`, include with `app.include_router()`.
- **Dependency injection**: Use `Depends(get_db)` for DB sessions, `Depends(get_current_user)` for auth, `Depends(get_tenant_member)` for tenant-scoped operations.
- **Schema naming**: `*Create`, `*Update`, `*Response` suffixes for Pydantic models.
- **Multi-tenancy**: All routers receive `tenant_id` via path parameter; `get_tenant_member` dependency validates membership.

## Dependencies

### Internal
- `../` (backend root) — `pyproject.toml` for dependencies, `alembic.ini` for migrations

### External
- fastapi, sqlalchemy[asyncio], pydantic-settings, PyJWT, bcrypt

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
