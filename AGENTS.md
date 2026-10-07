<!-- Generated: 2026-04-13 | Updated: 2026-05-18 -->

# Badminton Fee Management

## Purpose
CourtPay is a multi-service badminton group finance platform. It combines a FastAPI backend, a Next.js 16 frontend, an agent runtime, and an MCP service to manage tenants, members, expenses, payments, settlements, notifications, AI-assisted workflows, and supporting integrations such as Telegram and bank configuration. Onboarding is share-link driven: every member is a real user account attached via share_token + tenant_id in a single atomic transaction.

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
- Members may be linked to a real `User` account (`tenant_members.user_id` NOT NULL) or be a **ghost** (`user_id` NULL, PIN-only login via `/t/<id>/share/pin`). Both share the same share-token landing and the same member list. The ghost portal is a light, fast login path for casual players; see `docs/feature/share-onboarding.md` for the security model.
- `PLAN.md` is now a current-state architecture reference, not an implementation TODO list.

### Testing Requirements
- Backend: `cd backend && uv run pytest`
- Frontend: `cd frontend && bun test`
- Frontend lint: `cd frontend && bun run lint`
- Prefer validating only the changed surface first, then broader suites if the change spans services.

### Common Patterns
- **Multi-service local stack**: frontend + backend + agents + mcp + nginx + postgres
- **Multi-tenancy**: tenant-scoped product behavior across backend and frontend
- **Atomic register+join**: a share link's first POST creates the user and attaches the membership in one transaction. PIN, when the tenant requires it, is a form field not a separate page.
- **Ghost-portal PIN**: `POST /api/auth/ghost-login` authenticates against `tenant_members.pin_hash` for PIN-only rows and accepts linked rows as an alternate auth. Rate-limit + lockout + audit live in `app/services/auth/ghost_login.py`. Any PIN change / clear / merge bumps `tenant_members.auth_version`, which invalidates outstanding JWTs on the next member-scoped request.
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

## Code conventions

These rules are not derivable from code and are enforced across all service directories (`backend/`, `frontend/`, `agents/`, `mcp/`).

### Git staging — never sweep

`git add -A` and `git add .` are banned. They sweep unrelated work (other agents' in-progress changes, plans/reports from other sessions, build artifacts, secrets, large binaries) into one commit.

Always stage explicit paths. After staging, run `git diff --staged --name-only` and verify the list matches the work you actually did. If too much got staged, recover with `git restore --staged <path>` (or `.` to unstage all, preserving the working tree). Per-area detail lives in the relevant `CLAUDE.md` (e.g. `frontend/CLAUDE.md`).

### File naming

- TypeScript / Python / shell source files: kebab-case (`use-finance-actions.ts`, `bank-transfer.ts`, `build_and_push.sh`).
- React components: PascalCase exported names, but the file itself stays kebab-case (`MembersListView.tsx`, not `membersListView.tsx`).
- Hooks: kebab-case with `use-` prefix (`use-paginated-data.ts`).
- Tests: colocated `*.test.ts(x)` next to source, not in a sibling `__tests__/` directory unless the area already does so.

### Committing doc changes

Markdown lives at repo root (`README.md`, `PLAN.md`, `DEVELOPMENT.md`, `AGENTS.md`, `TUTORIAL.md`) and per-area (`backend/AGENTS.md`, `frontend/AGENTS.md`, `frontend/CLAUDE.md`). Do not commit a `docs/` directory unless the user explicitly asks — the convention is root-level. Plans and reports live under `plans/` and are stateful; treat them separately from evergreen docs.

### Pre-commit failures

If `pre-commit` blocks a commit because of pre-existing lint errors unrelated to your change, the work is still yours to land — bypass with `--no-verify` and note the pre-existing failures in the commit body. Never silently `--no-verify`; the commit message must record why.
