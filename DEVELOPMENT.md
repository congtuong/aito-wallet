# CourtPay Development Guide

Details live under `docs/operations/`; this page is the short entry point.

- Setup (prerequisites, env, compose, service commands, fresh DB):
  [`docs/operations/setup.md`](./docs/operations/setup.md)
- Testing (suites, e2e, agent harness): [`docs/operations/testing.md`](./docs/operations/testing.md)
- Deploy (CI images, prod compose, rollback): [`docs/operations/deploy.md`](./docs/operations/deploy.md)
- Troubleshooting: [`docs/operations/troubleshooting.md`](./docs/operations/troubleshooting.md)

## Quick start

Requires Docker + Compose, Python 3.13 with `uv`, and Bun 1.4+.

```bash
cp .env.example .env      # fill secrets
docker compose up -d
```

Endpoints: frontend `:3000`, API docs `:8000/docs`, agents `:8001`,
MCP `:8002` (`/mcp`, `/health`), nginx `:80`.

## Verify before pushing

```bash
cd backend  && uv run pytest
cd frontend && bun test && bun run lint && bunx tsc --noEmit && bun run build
cd mcp      && uv run pytest
cd agents   && uv run pytest
```

Fresh database: `cd backend && uv run python scripts/setup_db.py`.
Pre-commit: `pre-commit install` then `pre-commit run --all-files`.

## Docs

Start from [`docs/README.md`](./docs/README.md). Root files are entry points
only; the authority for behavior and rules is `docs/`.
