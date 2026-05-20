<!-- Generated: 2026-04-13 | Updated: 2026-05-18 -->

# Badminton Fee Management

## Purpose
CourtPay is a multi-service badminton group finance platform. It combines a FastAPI backend, a Next.js 16 frontend, an agent runtime, and an MCP service to manage tenants, members, ghost-member share flows, expenses, payments, settlements, notifications, AI-assisted workflows, and supporting integrations such as Telegram and bank configuration.

## Key Files
| File | Description |
|------|-------------|
| `README.md` | Product overview, feature summary, and quick-start entry point |
| `DEVELOPMENT.md` | Local setup, daily development workflow, and validation commands |
| `PLAN.md` | Current architecture snapshot: services, major domains, and API/runtime topology |
| `docker-compose.yml` | Default local stack for db, backend, frontend, mcp, agents, and nginx |
| `docker-compose.dev.yml` | Development-oriented compose variant |
| `docker-compose.prod.yml` | Production-oriented compose variant |
| `.env.example` | Environment variable template for local setup |
| `main.py` | Placeholder root entry file; product code lives in service directories |

## Subdirectories
| Directory | Purpose |
|-----------|---------|
| `backend/` | FastAPI API, SQLAlchemy models, routers, services, auth, and backend tests |
| `frontend/` | Next.js 16 app for authenticated flows, public ghost portal, copilot surfaces, and UI components |
| `agents/` | Agent service used by the product for AI/agent workflows |
| `mcp/` | MCP service used by the agent/runtime integration |
| `nginx/` | Reverse-proxy configuration for the local/prod stack |
| `tests/` | Root-level tests outside the backend/frontend app-specific suites |
| `data/` | Local persisted runtime data such as Postgres volume contents |
| `state/` | Runtime state and control files |

## For AI Agents

### Working In This Directory
- Read `frontend/AGENTS.md` or `backend/AGENTS.md` before making scoped changes in those areas.
- The default local stack is compose-based and includes more than just frontend/backend.
- Frontend user traffic typically goes through `nginx`, while internal services talk over the compose network.
- The repo contains ghost-member and authenticated experiences; do not assume all users have full accounts.
- `PLAN.md` is now a current-state architecture reference, not an implementation TODO list.

### Testing Requirements
- Backend: `cd backend && uv run pytest`
- Frontend: `cd frontend && bun test`
- Frontend lint: `cd frontend && bun run lint`
- Prefer validating only the changed surface first, then broader suites if the change spans services.

### Common Patterns
- **Multi-service local stack**: frontend + backend + agents + mcp + nginx + postgres
- **Multi-tenancy**: tenant-scoped product behavior across backend and frontend
- **Ghost-member flows**: public PIN-based access coexists with full-account auth
- **Typed boundaries**: backend schemas and frontend `lib/types.ts` define most integration contracts
- **Compose-first development**: infra and service relationships are easiest to understand from compose files

## Dependencies

### Internal
- `backend/AGENTS.md` — backend-specific guidance
- `frontend/AGENTS.md` — frontend-specific guidance
- `PLAN.md` — architecture and runtime map

### External
- PostgreSQL 17
- Docker Compose
- uv / Python 3.13
- Bun / Node.js 22+

## Deployment
Production deployment is organized around `docker-compose.prod.yml` plus the `nginx/` reverse proxy. Local `docker-compose.yml` also runs auxiliary `agents` and `mcp` services, so changes to API contracts may affect more than the frontend.

<!-- MANUAL: Custom project notes can be added below -->
