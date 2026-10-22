<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-05-18 -->

# Backend

## Purpose
FastAPI backend for CourtPay. It owns authentication, tenant and member management, ghost-member access, expenses, payments, settlements, recurring flows, notifications, reports, bank configuration, and agent-related API surfaces. The backend uses async SQLAlchemy, JWT auth, Alembic migrations, and a domain-oriented service layout.

## Key Files
| File | Description |
|------|-------------|
| `pyproject.toml` | Backend Python dependencies and pytest/dev tooling |
| `Dockerfile` | Container image for the API service |
| `alembic.ini` | Alembic configuration |
| `uv.lock` | Locked Python dependency graph for uv |
| `app/main.py` | FastAPI app setup, CORS, router registration, and `/health` |
| `tests/conftest.py` | Shared backend test fixtures and SQLite compatibility setup |
| `e2e/README.md` | Live-stack e2e suite (real HTTP against a running dev stack) |

## Subdirectories
| Directory | Purpose |
|-----------|---------|
| `app/` | Application code: models, schemas, routers, services, auth, and shared infrastructure |
| `tests/` | Backend pytest suite covering services, routers, security, and integration behavior |
| `e2e/` | Live-stack e2e suite — real HTTP against a running dev stack, not part of the default pytest run |
| `alembic/` | Database migration scripts |

## For AI Agents

### Working In This Directory
- Run `uv sync` to install dependencies.
- Run the API with `uv run uvicorn app.main:app --reload`.
- `app/main.py` is the source of truth for the currently active router surface.
- This backend supports both full-account and ghost-member flows.
- Table creation happens in the lifespan handler for local/dev startup; production migrations still belong to Alembic.

### Testing Requirements
- Full backend suite: `uv run pytest`
- Coverage run: `uv run pytest --cov=app --cov-report=term-missing`
- Live-stack e2e suite: `uv run pytest e2e -q` (needs `docker compose -f docker-compose.dev.yml -f docker-compose.e2e.yml up -d db redis backend worker`)
- Prefer router tests for API contract changes and service tests for domain-logic changes.
- Keep multi-tenant and auth/ghost boundaries covered when changing access rules.

### Common Patterns
- **Thin routers, rich services**
- **Async SQLAlchemy sessions** via shared DB dependency
- **Repository + activity logging** for common persistence and audit behavior
- **Domain folders under `app/services/`** for business logic organization
- **Ghost + authenticated auth paths** living side by side

## Dependencies

### Internal
- `app/AGENTS.md` — app-core guidance
- `tests/AGENTS.md` — backend testing guidance

### External
- FastAPI
- SQLAlchemy asyncio + asyncpg
- Alembic
- PyJWT
- passlib/bcrypt
- pytest / pytest-asyncio / httpx / aiosqlite

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
