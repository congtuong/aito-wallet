# CourtPay Development Guide

## Prerequisites
- Docker & Docker Compose
- Python 3.13 with [uv](https://github.com/astral-sh/uv)
- Bun / Node.js 22+
  - Docker builds pin `oven/bun`; it must be **1.4.x or newer**. Bun 1.3.x
    cannot load Next 16's compiled app-page runtime and `next build` fails with
    "Expected CommonJS module to have a function wrapper" while collecting page
    data for `/_not-found`.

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
uv run alembic upgrade head   # later revisions; on an empty database it tells you to run setup_db.py
```

> **Fresh database.** `python scripts/setup_db.py` is the bootstrap: it
> creates the base tables from the models, stamps the head revision and then
> applies the PostgreSQL objects that only exist in migrations (the partial
> unique index on pending settlement batches, and the notification
> `has_pending` trigger/index). `alembic upgrade head` refuses to run on a
> database with no application schema, because revision 001 alters tables the
> bootstrap owns.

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
A push to `main` runs `.github/workflows/production.yml`:

1. **Build** — a matrix job builds `backend`, `mcp`, `agents`, `nginx` and
   `frontend` on GitHub's runners for `linux/amd64`, using the GitHub Actions
   build cache.
2. **Push** — each image is pushed to Docker Hub twice:
   `congtuong/courtpay-<service>:<commit-sha>` (the deploy unit) and
   `:latest` (human convenience).
3. **Deploy over Cloudflare Access** — the job installs `cloudflared` and
   `sshpass`, connects to the server through `cloudflared access ssh`, and
   copies only `docker-compose.prod.yml` and a generated `.env` into the
   temporary `${PROD_PATH}/.courtpay-deploy`. It writes
   `IMAGE_TAG=<commit-sha>` into that `.env`, exports `PROD_PATH` for compose,
   logs in to Docker Hub when a token is present, then runs
   `docker compose pull` and `up -d --no-build --wait`. It runs the DB setup
   inside the backend image and health-checks. The compose checkout is
   removed on exit; Postgres and Qdrant data live under
   `${PROD_PATH}/data/db` and `${PROD_PATH}/data/qdrant`.

The production server never compiles anything; it only pulls the images built
by the workflow.

> [!NOTE]
> `docker-compose.prod.yml` declares its two subnets explicitly
> (`COURTPAY_INTERNAL_SUBNET` / `COURTPAY_DEFAULT_SUBNET`, defaults
> `10.213.0.0/24` and `10.213.1.0/24`). Without this, Compose asks Docker's
> shared default address pools for a subnet, which fails on hosts with many
> networks: `all predefined address pools have been fully subnetted`.
> If an old `courtpay_default` / `courtpay_internal` network exists with a
> different subnet, remove it once (containers must be stopped):
> `docker network rm courtpay_default courtpay_internal`, or prune only unused
> networks with `docker network prune -f`. The deploy script already removes
> an *empty* stale project network before `up`.

Required repository secrets:

| Secret | Purpose |
|---|---|
| `DOCKERHUB_USERNAME` / `DOCKERHUB_TOKEN` | push in CI; server login when pulling private images |
| `CLOUDFLARED_SSH_HOST` | `ssh.goihangchuan.vn` |
| `CLOUDFLARED_SSH_USER` | `tuongnc` |
| `CLOUDFLARED_SSH_PASSWORD` | SSH password |
| `PROD_PATH` | `/space2/tuongnc` |
| `PROD_ENV_FILE` | full production `.env`; must include `PROXY_AUTH_TOKEN` and the usual values. The workflow exports `PROD_PATH` to compose automatically. |

The previous direct-SSH secrets (`PROD_HOST`, `PROD_USERNAME`, `PROD_SSH_KEY`,
`PROD_PORT`) are no longer read by the workflow; the deployment now goes
through Cloudflare Access, and `PROD_PATH` is the remote working directory.

> [!NOTE]
> The runner reaches the server with `ssh <user>@<host>`, where the SSH config
> uses `cloudflared access ssh --hostname %h`. This must complete without an
> interactive browser prompt (a bypass policy or an Access service token).
> The compose checkout is `${PROD_PATH}/.courtpay-deploy` and is deleted
> when the step exits, even on failure. Persistent data is outside it:
> Postgres in `${PROD_PATH}/data/db` and Qdrant in
> `${PROD_PATH}/data/qdrant`. Docker images live in the Docker data root,
> not in either directory; make sure that root has space.

**Option B: Local Script (Manual)**
To build and push all production images manually from your local machine:
```bash
# Make sure you are logged in to Docker Hub: docker login
./scripts/build_and_push.sh
```
The script pushes only `:latest`. To deploy those builds, set
`IMAGE_TAG=latest` in the server's `.env` (or on the compose command line).

### 2. Configure Server Environment Variables
Ensure the remote production server has its `.env` configured with the correct runtime environment variables:
```env
NEXT_PUBLIC_API_URL=https://courtpay.yourdomain.com
NEXT_PUBLIC_AGENTS_URL=https://courtpay.yourdomain.com
JWT_SECRET=your-production-jwt-secret
PROXY_AUTH_TOKEN=<openssl rand -hex 32>
POSTGRES_PASSWORD=<strong database password, must match DATABASE_URL>
# ... other required production variables
```
> [!NOTE]
> The pre-built frontend image utilizes **Runtime Environment Substitution**. When the container starts, `/entrypoint.sh` automatically scans the Next.js bundle and replaces baked-in placeholders with these actual runtime values. If left blank, they safely default to relative paths routed automatically via Nginx.

### 3. Apply Deployment on the Server
The workflow does this automatically over Cloudflare Access. For a manual
deploy (SSH through Cloudflare on your own machine), work from a temporary
directory on the server, pin the image tag, and pull without building:

```bash
mkdir -p /space2/tuongnc/.courtpay-deploy && cd /space2/tuongnc/.courtpay-deploy
# copy docker-compose.prod.yml and .env here (with IMAGE_TAG=<commit-sha>)
export PROD_PATH=/space2/tuongnc
docker compose -f docker-compose.prod.yml pull
docker compose -f docker-compose.prod.yml up -d --no-build --wait
docker compose -f docker-compose.prod.yml exec -T backend uv run python scripts/setup_db.py
cd / && rm -rf /space2/tuongnc/.courtpay-deploy
# Data remains at /space2/tuongnc/data/{db,qdrant}.
```

Rollback is the same sequence with the previous SHA; the tag is immutable and
still on Docker Hub.

### Moving existing data to PROD_PATH

The old production volumes lived in `~/data`. Run this only from a directory
that contains the production compose file, and only after the stack is stopped.

```bash
set -euo pipefail

export PROD_PATH=/space2/tuongnc
DEPLOY_DIR="$PROD_PATH/.courtpay-deploy"

test -f "$DEPLOY_DIR/docker-compose.prod.yml"
cd "$DEPLOY_DIR"

docker compose -f docker-compose.prod.yml down

# Refuse to copy over a live or partially stopped stack.
test -z "$(docker compose -f docker-compose.prod.yml ps --status running -q)"

mkdir -p "$PROD_PATH/data"
test ! -e "$PROD_PATH/data/db"
test ! -e "$PROD_PATH/data/qdrant"

test -d "$HOME/data/db"
mv "$HOME/data/db" "$PROD_PATH/data/db"
if [ -d "$HOME/data/qdrant" ]; then
  mv "$HOME/data/qdrant" "$PROD_PATH/data/qdrant"
fi
```

With `set -e`, any failed stop/check/move aborts before the next step. Do not
run the `mv` commands while Postgres or Qdrant is running.


## Architecture Notes
- `backend/` is the primary API and business-logic service.
- `frontend/` contains the authenticated tenant app, the public share-link landing, and the post-registration Telegram-link nudge.
- `agents/` and `mcp/` support the app's AI/agent runtime integration.
- `nginx/` is the public-facing reverse proxy in compose-based environments.
- New-member onboarding is share-token driven: the share landing pushes to `/register?share_token=…&tenant_id=…`; the backend creates the user and attaches the membership atomically.
- The API is served through nginx, so the socket peer is the proxy. nginx writes the resolved client address to `X-Client-IP` and stamps `X-Proxy-Auth` with `PROXY_AUTH_TOKEN`; the API trusts the header only when that secret matches. `X-Forwarded-For` is never used for identity, and `TRUSTED_PROXY_CIDRS` is an optional extra gate (see `.env.example`). The PIN-login rate limiter and its audit trail use that address. Generate the secret once with `openssl rand -hex 32` and give both nginx and the API the same value.
- On Docker Desktop, published ports are SNATed to the bridge gateway, so nginx sees that gateway as every client. The same secret still prevents spoofing, but per-client buckets need a Linux host with `userland-proxy: false` (or a host-level proxy) so the real source survives to nginx.
- The PIN-login rate limiter runs on Redis and **fails closed**: if Redis is unreachable the endpoint answers `503 rate_limiter_unavailable` instead of letting unlimited attempts through.
- Provider webhooks (`/api/webhooks/…`) are unauthenticated until the per-user secret is checked, and their bodies are parsed first. nginx bounds them with a per-IP `webhook_limit` zone (5 r/s, burst 20) on top of the 10 MB body cap; the provider retries with backoff, so a `429` is safe.
- Cache failures are bounded: `REDIS_SOCKET_TIMEOUT_SECONDS` (default 1s) applies to connect and read, so a paused or unreachable Redis fails the cache call instead of holding the request. The API then either serves from the database (lenient callers) or answers `503` (`strict`, e.g. the PIN limiter).
- When the database pool is exhausted the API answers **`503 database_busy`** with `Retry-After: 2`; a connection-level failure (database restart) answers **`503 database_unavailable`** with `Retry-After: 5`. Neither is reported as a 500.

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
- [docs/README.md](./docs/README.md) — user/admin feature guides
- [agents/courtpay_agents/agent/skills/](./agents/courtpay_agents/agent/skills/EGM.md) —
  module skills: the agent's per-module tools and operating rules
