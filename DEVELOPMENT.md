# CourtPay Development Guide

## Prerequisites
- Docker & Docker Compose
- Python 3.13 with [uv](https://github.com/astral-sh/uv)
- Bun / Node.js 22+

## Environment Setup
```bash
cp .env.example .env
```
Update the env file with any required secrets or overrides such as database, JWT, and MCP-related settings.

## Run the Full Local Stack
```bash
docker compose up -d
```
This starts:
- PostgreSQL
- FastAPI backend
- Next.js frontend
- MCP service
- Agent service
- Nginx reverse proxy

### Default local endpoints
- Frontend: `http://localhost:3000`
- Backend docs: `http://localhost:8000/docs`
- Agents: `http://localhost:8001`
- MCP: `http://localhost:8002`
- Nginx: `http://localhost`

## Service-by-Service Development

### Backend
```bash
cd backend
uv sync
uv run uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
bun install
bun run dev
```

## Common Commands

### Backend
```bash
cd backend
uv run pytest
uv run pytest --cov=app --cov-report=term-missing
uv run alembic upgrade head
```

### Frontend
```bash
cd frontend
bun test
bun run lint
bun run build
```

## Architecture Notes
- `backend/` is the primary API and business-logic service.
- `frontend/` contains authenticated product flows and the public ghost-member share portal.
- `agents/` and `mcp/` support the app's AI/agent runtime integration.
- `nginx/` is the public-facing reverse proxy in compose-based environments.
- Ghost-member registration works by creating a full user account and auto-linking memberships by phone when possible.

## Testing Guidance
- Prefer targeted tests for the area you changed before running broad suites.
- Backend tests are pytest-based and use SQLite-compatible overrides in `backend/tests/conftest.py`.
- Frontend tests use Bun + Testing Library.
- For UI changes, run `bun run lint` in addition to relevant tests.

## Documentation Map
- [README.md](./README.md) — overview and quick start
- [PLAN.md](./PLAN.md) — architecture snapshot
- [AGENTS.md](./AGENTS.md) — repo guidance for AI agents
