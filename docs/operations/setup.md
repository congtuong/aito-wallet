# Setup

## Prerequisites

- Docker + Docker Compose
- Python 3.13 with `uv`
- Bun 1.4+ (Next 16 refuses Bun 1.3 during `next build`)

## Environment

```bash
cp .env.example .env
```

Fill DB/JWT/MCP secrets. Every service reads the same `.env` through compose;
no service keeps secrets in source. Compose is the only place the services are
wired together.

## Run the stack

```bash
docker compose up -d
```

| Service | URL |
|---|---|
| frontend | http://localhost:3000 |
| backend docs | http://localhost:8000/docs |
| agents | http://localhost:8001 |
| MCP | http://localhost:8002 (`/mcp`, `/health`) |
| nginx | http://localhost |

## Service by service

```bash
# backend (package is courtpay, not app)
cd backend && uv sync
uv run uvicorn courtpay.main:app --reload

cd frontend && bun install && bun run dev
cd mcp && uv sync && uv run uvicorn courtpay_mcp.main:app --reload
cd agents && uv sync && uv run uvicorn courtpay_agents.main:app --reload
```

## Database

- Fresh database: `cd backend && uv run python scripts/setup_db.py` — creates
  the tables from models, stamps Alembic head, then applies the
  PostgreSQL-only objects (settlement partial index, notification
  `has_pending` trigger). `alembic upgrade head` alone refuses an empty schema.
- Later revisions: `uv run alembic upgrade head`.
- The worker service runs `python -m arq courtpay.tasks.worker.WorkerSettings`;
  email/Telegram are not delivered until it is up.

## Pre-commit

`pre-commit install` then `pre-commit run --all-files`. Hooks: whitespace,
YAML/JSON/TOML, large files, secrets, ruff, bandit, ESLint, prettier.
