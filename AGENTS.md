<!-- Generated: 2026-04-13 | Updated: 2026-04-13 -->

# Badminton Fee Management

## Purpose
SaaS-scale group expense management for badminton groups (and beyond). Multi-tenant architecture with ghost members, multiple payment sources, flexible expense splitting (equal/custom/percentage), peer-to-peer transfers, recurring expenses, and full audit trail. Built with a clean DDD backend and modern Next.js frontend.

## Key Files
| File | Description |
|------|-------------|
| `PLAN.md` | Definitive project plan — database schema, API endpoints, architecture, implementation phases |
| `docker-compose.yml` | PostgreSQL 17 + backend (FastAPI) + frontend (Next.js) services |
| `pyproject.toml` | Root Python project config (placeholder; actual deps in `backend/`) |
| `main.py` | Root entry point (placeholder; actual app in `backend/app/`) |
| `.env` | Environment variables (DATABASE_URL, JWT_SECRET, CORS_ORIGINS) |
| `.env.example` | Template for environment variables |
| `.python-version` | Python version pin (3.13) |

## Subdirectories
| Directory | Purpose |
|-----------|---------|
| `backend/` | FastAPI backend with SQLAlchemy, Alembic migrations, and domain-driven services (see `backend/AGENTS.md`) |
| `frontend/` | Next.js 16 frontend with TailwindCSS, shadcn/ui, GSAP animations (see `frontend/AGENTS.md`) |
| `state/` | Runtime state files (e.g., cancel signals) |

## For AI Agents

### Working In This Directory
- Read `PLAN.md` first — it is the authoritative source for database schema, API design, and architecture decisions
- Backend runs on port 8000, frontend on port 3000
- Use `uv` for Python package management (not pip)
- Start services with `docker compose up` from this directory
- Database: PostgreSQL 17, async via asyncpg + SQLAlchemy

### Testing Requirements
- Backend tests: `cd backend && uv run pytest` (pytest + pytest-asyncio + aiosqlite for test DB)
- Frontend tests: `cd frontend && npm test`
- Target: 80%+ coverage

### Common Patterns
- **DDD (Domain-Driven Design)**: Backend services organized by domain folder (`services/{domain}/`) with protocol + implementation
- **SOLID principles**: Services depend on protocols (typing.Protocol), not concrete implementations
- **Strategy pattern**: SplitStrategy (equal/custom/percentage), PaymentParser (SePay/extensible), NotificationChannel (in-app/extensible)
- **Multi-tenancy**: All data scoped by `tenant_id`, enforced via `get_tenant_member` dependency
- **All monetary values in VND (integer)**: No decimals, stored in smallest unit

## Dependencies

### Infrastructure
- PostgreSQL 17 — primary database
- Docker Compose — local development runtime
- uv — Python package manager

### External
- See `backend/pyproject.toml` for backend dependencies
- See `frontend/package.json` for frontend dependencies

<!-- MANUAL: Custom project notes can be added below -->
