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

## Pre-commit Hooks
This codebase is equipped with `pre-commit` to enforce linting (Ruff, ESLint), formatting (Prettier, ruff-format), and security checks (Bandit, detect-secrets) automatically.

### 1. Install pre-commit
You can install `pre-commit` globally or locally in your environment:
```bash
# Using uv (recommended)
uv tool install pre-commit

# Or using pip
pip install pre-commit
```

### 2. Register Git Hooks
Install the hooks to run automatically before every git commit:
```bash
pre-commit install
```

### 3. Run Checks Manually
You can run the checks manually at any time on staged files or across the entire codebase:
```bash
# Run only on staged files
pre-commit run

# Run on all files in the repository
pre-commit run --all-files
```
Always make sure all checks pass before pushing your code.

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

## Production Deployment

### 1. Build and Push Images (CI/CD or Locally)
Since the production server has limited capacity and cannot compile the Next.js frontend locally, all production Docker images must be pre-built and pushed to Docker Hub.

**Option A: GitHub Actions (Automated)**
Pushes or merges to the release/main branch trigger the `.github/workflows/production.yml` workflow, which:
1. Logs into Docker Hub.
2. Builds optimized Docker images for all services.
3. Pushes them to Docker Hub.
4. SSHs into the production server, runs `docker compose pull`, and restarts the containers.

**Option B: Local Script (Manual)**
To build and push all production images manually from your local machine:
```bash
# Make sure you are logged in to Docker Hub: docker login
./scripts/build_and_push.sh
```

### 2. Configure Server Environment Variables
Ensure the remote production server has its `.env` configured with the correct runtime environment variables:
```env
NEXT_PUBLIC_API_URL=https://courtpay.yourdomain.com
NEXT_PUBLIC_AGENTS_URL=https://courtpay.yourdomain.com
JWT_SECRET=your-production-jwt-secret
# ... other required production variables
```
> [!NOTE]
> The pre-built frontend image utilizes **Runtime Environment Substitution**. When the container starts, `/entrypoint.sh` automatically scans the Next.js bundle and replaces baked-in placeholders with these actual runtime values. If left blank, they safely default to relative paths routed automatically via Nginx.

### 3. Apply Deployment on the Server
To update the server to the latest pushed images, run the following on the remote server:
```bash
# 1. Pull the latest pre-built images from Docker Hub
docker compose -f docker-compose.prod.yml pull

# 2. Restart the stack using the new images without locally compiling
docker compose -f docker-compose.prod.yml up -d --no-build
```


## Architecture Notes
- `backend/` is the primary API and business-logic service.
- `frontend/` contains the authenticated tenant app, the public share-link landing, and the post-registration Telegram-link nudge.
- `agents/` and `mcp/` support the app's AI/agent runtime integration.
- `nginx/` is the public-facing reverse proxy in compose-based environments.
- New-member onboarding is share-token driven: the share landing pushes to `/register?share_token=…&tenant_id=…`; the backend creates the user and attaches the membership atomically.
- The API is served through nginx, so the socket peer is the proxy. nginx writes the resolved client address to `X-Client-IP` and stamps `X-Proxy-Auth` with `PROXY_AUTH_TOKEN`; the API trusts the header only when that secret matches. `X-Forwarded-For` is never used for identity, and `TRUSTED_PROXY_CIDRS` is an optional extra gate (see `.env.example`). The PIN-login rate limiter and its audit trail use that address. Generate the secret once with `openssl rand -hex 32` and give both nginx and the API the same value.
- On Docker Desktop, published ports are SNATed to the bridge gateway, so nginx sees that gateway as every client. The same secret still prevents spoofing, but per-client buckets need a Linux host with `userland-proxy: false` (or a host-level proxy) so the real source survives to nginx.
- The PIN-login rate limiter runs on Redis and **fails closed**: if Redis is unreachable the endpoint answers `503 rate_limiter_unavailable` instead of letting unlimited attempts through.

## Testing Guidance
- Prefer targeted tests for the area you changed before running broad suites.
- Backend tests are pytest-based and use SQLite-compatible overrides in `backend/tests/conftest.py`.
- Frontend tests use Bun + Testing Library.
- For UI changes, run `bun run lint` in addition to relevant tests.

### Live-stack e2e suite
`backend/e2e/` drives the API over real HTTP against a running dev stack
(ghost portal: PIN login, lockout, register+join, PIN reset). It is not
part of the default pytest run — it needs a live stack.

```bash
docker compose -f docker-compose.dev.yml -f docker-compose.e2e.yml up -d db redis backend worker
cd backend && uv run pytest e2e -q
```

The override file publishes Postgres on host port `5436` (5433 is taken on
some machines) and turns on `EMAIL_LOG_CODES`, so the suite reads the
email verification code from the container logs instead of a mailbox.
See `backend/e2e/README.md`.

### Agent scenario suite
`agents/scenarios/` holds 30 scenarios (70 turns) that drive the real
AG-UI endpoint against the dev stack. It is the regression net for the
assistant: routing, tool choice, and the multi-turn chains.

```bash
docker compose -f docker-compose.dev.yml -f docker-compose.e2e.yml up -d
docker compose -f docker-compose.dev.yml -f docker-compose.e2e.yml exec -T -w /app \
  -e PYTHONPATH=/app agents uv run python scripts/simulate_user_cases.py
```

`scripts/measure_chat_latency.py` measures a real turn (first event,
total, tool calls, answer).

### Agent eval harness
`agents/harness/` is the eval framework: the eval format, the graders
(code, model, human), the runner with pass@k / pass^k, the baseline
diff and the coverage report. The corpus is `agents/scenarios/` plus
`agents/evals/`.

```bash
docker compose -f docker-compose.dev.yml -f docker-compose.e2e.yml up -d
docker compose -f docker-compose.dev.yml -f docker-compose.e2e.yml exec -T -w /app \
  -e PYTHONPATH=/app agents uv run python scripts/run_harness.py run
docker compose -f docker-compose.dev.yml -f docker-compose.e2e.yml exec -T -w /app \
  -e PYTHONPATH=/app agents uv run python scripts/run_harness.py check-rules
```

`check-rules` compares the prose in the module skills with the tool
catalogue of the MCP server: a tool call the rules mention with a
parameter the tool does not have is a bug the model hits at runtime.

## Documentation Map
- [README.md](./README.md) — overview and quick start
- [PLAN.md](./PLAN.md) — architecture snapshot
- [AGENTS.md](./AGENTS.md) — repo guidance for AI agents
