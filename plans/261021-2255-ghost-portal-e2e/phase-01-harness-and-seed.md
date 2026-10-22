---
title: "Phase 01 — E2E harness and seed"
phase: 01
status: done
depends_on: []
---

# Phase 01 — E2E harness and seed

## Goal
A live-stack e2e harness that seeds its own data, talks to the running
backend over HTTP, and can read the email verification code from the
container logs.

## Files
- `docker-compose.e2e.yml` (new) — dev-stack override for the e2e run.
- `backend/e2e/conftest.py`, `backend/e2e/seed.py`, `backend/e2e/README.md` (new, phase 02).
- `backend/pyproject.toml` — `e2e` marker + `testpaths = ["tests"]`.

## Stack facts (verified)
- Host port 5433 is taken by another project's container (`agentos-db`), so
  the dev compose file's `5433:5432` mapping fails to bind. The override
  republishes Postgres on **5436**; the backend still reaches it over the
  compose network as `db:5432` (`DATABASE_URL` in `.env`).
- Images `congtuong/courtpay-backend:latest` etc. already exist locally, so
  `up` does not rebuild.
- `EMAIL_LOG_CODES=true` (backend + worker) makes both containers print
  `email-verification-code email=<email> code=<123456>`, so the suite can
  read the code from `docker compose logs` instead of a real mailbox.

## Run
```bash
docker compose -f docker-compose.dev.yml -f docker-compose.e2e.yml up -d db redis backend worker
cd backend && uv run pytest e2e -q
```

## Validation
- `curl http://localhost:8000/health` → `{"status":"ok"}`.
- `docker compose -f docker-compose.dev.yml -f docker-compose.e2e.yml exec -T db psql -U app -d badminton -c "select count(*) from tenants;"` → reachable.

## Risk
- The e2e suite writes to the same dev Postgres the running app uses. It
  cleans up everything it creates and never touches pre-existing rows.
