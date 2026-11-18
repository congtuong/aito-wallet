# Badminton Fee Management

## Purpose
CourtPay is a multi-service badminton group finance platform. It combines a FastAPI backend, a Next.js 16 frontend, an agent runtime, and an MCP service to manage tenants, members, expenses, payments, settlements, notifications, AI-assisted workflows, and supporting integrations such as Telegram and bank configuration. Onboarding is share-link driven: every member is a real user account attached via share_token + tenant_id in a single atomic transaction.

## Docs map (read before changing behavior)
Start at [`docs/README.md`](./docs/README.md); it maps a task to one document.
- Architecture: [`docs/architecture/`](./docs/architecture/) — overview, backend, frontend, agents+MCP, data model.
- Domain rules: [`docs/domain/`](./docs/domain/) — money, events, notifications, members/auth.
- Operations: [`docs/operations/`](./docs/operations/) — setup, testing, deploy, troubleshooting.
- User/admin guides: [`docs/features/`](./docs/features/), tutorial in [`docs/guides/tutorial.md`](./docs/guides/tutorial.md).
- Per-directory `EGM.md` files carry only that directory's invariants and gotchas.
- `docs/history/` and `plans/` are stateful evidence, not authority.

## Key Files
| File | Description |
|------|-------------|
| `README.md` | Product overview and quick-start entry point |
| `DEVELOPMENT.md` | Local setup entry (details in `docs/operations/`) |
| `docs/README.md` | Task → document router for people and agents |
| `docker-compose.yml` | Default local stack for db, backend, frontend, mcp, agents, and nginx |
| `docker-compose.dev.yml` / `docker-compose.prod.yml` | Development and production topologies |
| `.env.example` | Environment variable template for local setup |
| `main.py` | Placeholder root entry file; product code lives in service directories |

## Subdirectories
| Directory | Purpose |
|-----------|---------|
| `backend/` | FastAPI API, SQLAlchemy models, routers, services, auth, and backend tests. Python package: `courtpay/` |
| `frontend/` | Next.js 16 app for authenticated flows, public ghost portal, copilot surfaces, and UI components |
| `agents/` | Agent service used by the product for AI/agent workflows. Python package: `courtpay_agents/` |
| `mcp/` | MCP service used by the agent/runtime integration. Python package: `courtpay_mcp/` |
| `nginx/` | Reverse-proxy configuration for the local/prod stack |
| `tests/` | Root-level tests outside the backend/frontend app-specific suites |
| `data/` | Local persisted runtime data such as Postgres volume contents |
| `state/` | Runtime state and control files |

## For AI Agents

### Working In This Directory
- Read `frontend/AGENTS.md` or `backend/AGENTS.md` before making scoped changes in those areas.
- The default local stack is compose-based and includes more than just frontend/backend.
- Frontend user traffic typically goes through `nginx`, while internal services talk over the compose network.
- Members may be linked to a real `User` account (`tenant_members.user_id` NOT NULL) or be a **ghost** (`user_id` NULL, PIN-only login via `/t/<id>/share/pin`). Both share the same share-token landing and the same member list. The ghost portal is a light, fast login path for casual players; see `docs/features/share-onboarding.md` for the security model.
- Architecture decisions and service topology live in `docs/architecture/`; `docs/history/architecture-snapshot.md` is the older stateful snapshot, not the authority.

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
- **Typed boundaries**: backend schemas and frontend `lib/types/` define most integration contracts
- **Compose-first development**: infra and service relationships are easiest to understand from compose files

## Dependencies

### Internal
- `backend/AGENTS.md` — backend-specific guidance
- `frontend/AGENTS.md` — frontend-specific guidance
- `docs/architecture/agents-mcp.md` — architecture and runtime map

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

### Structural constraints (enforced by `sentrux check`)

Run `sentrux check .` before committing. The rules live in `.sentrux/rules.toml` and
encode the boundaries below. `sentrux gate --save .` records the current Quality Signal
as the baseline for the next change.

- **No dependency cycles.** The graph must stay acyclic. Two patterns break this if you
  are not careful:
  - A module that both `main` imports *and* imports `main` back. The MCP tool modules
    (`mcp/courtpay_mcp/tools/_register_*.py`) resolve their session factory through
    `sys.modules["courtpay_mcp.main"].get_db` at call time on purpose — a static
    `import courtpay_mcp.main` there closes a cycle, because `main` imports the tool
    modules to register their tools.
  - The backend service layer reaches sibling services through the port modules
    (`backend/courtpay/services/{transfers,settlements,cash_outs}/port.py`), which
    resolve their target **by name** via `importlib.import_module(...)`. A static
    `from courtpay.services.x.service import Y` there re-creates the edge the port
    exists to break.
- **Per-function cyclomatic complexity ≤ 5** in `backend/courtpay/`,
  `agents/courtpay_agents/` and `mcp/courtpay_mcp/`. A function that grows past that
  is split into named helpers rather than nested deeper. The frontend has a separate
  ceiling (25) — see `max_cc` in `.sentrux/rules.toml`.
- **Layering:** routers → services → shared → schemas → models. Models and schemas
  never reach up into services or routers.
- **Service isolation:** `mcp/` and `agents/` never import `backend/`. They are HTTP
  clients, not sibling packages.

### Where code lives

- **The MCP tool schemas live in `mcp/courtpay_mcp/tools/_register_<domain>.py`**, one
  module per domain, each holding the `@mcp.tool()` functions the model sees. The
  implementation lives in the matching `tools/<domain>_tools.py`. `main.py` imports the
  registration modules (that import is what registers the tools) and re-exports the
  tool functions, so `from courtpay_mcp.main import <tool>` keeps working.
- **The two biggest MCP tool modules are split by concern**:
  `expense_tools.py` re-exports from `_expense_validation`, `_expense_members`,
  `_expense_shares`, `_expense_create`, `_expense_detail`, `_expense_close`,
  `_expense_cancel` and `_expense_update`; `settlement_tools.py` re-exports from
  `_settlement_batches`, `_settlement_bank`, `_settlement_debts` and
  `_settlement_transfers`.
- **A backend service is split into a mixin per concern**, and the service class
  inherits them:
  - `services/cash_outs/` — `validation.py`, `line_items.py`, `shares.py`, `transfers.py`,
    `lifecycle.py`, `updates.py`, `queries.py`
  - `services/settlements/` — `batches.py`, `fifo.py`, `net_settlement.py`, `bank.py`,
    `queries.py`, `helpers.py`
  - `services/payments/` — `payment_webhooks.py`, `manual.py`, `reviews.py`, `qr.py`,
    `bank_list.py`
  - `services/transfers/` — `validation.py`, `summary.py`, `notifications.py`, `updates.py`,
    `recalculate.py`
  - `services/auth/` — `verification_codes.py`, `verification_oauth.py`
  The mixins keep the service's public methods available on the service class, so
  `from courtpay.services.payments.service import PaymentService` still works.
- **The backend's auth routes are split by concern** into `registration.py`,
  `password.py`, `profile.py` and `oauth.py`, with `auth_dependencies.py` holding the
  FastAPI dependencies and token helpers they share. `auth.py` mounts the four
  routers — before its own `/me` route, so the more specific paths match first.
- **The Telegram bot's handlers are grouped by concern** under
  `agents/courtpay_agents/telegram_bot/`: `session_commands` (`/start`, `/help`,
  `/switch`, `/sessions`, `/new`, `/delete`), `callbacks` (the inline buttons),
  `messages` (non-command messages), `media` (photos), `agent_run` (running the agent),
  `agent_helpers` (error classification, the event stream), `_manual_common` /
  `_manual_debts` / `_manual_settle` / `_manual_replies` (the manual commands).
  `handlers.py` is the façade: it holds the collaborators the tests patch and
  re-exports the entry points.
- **The frontend's `lib/` is the shared layer** and `components/` the feature layer.
  A feature's API client, its types, its UI primitives, its helpers, its hooks
  and its context live with the feature, under `components/<feature>/{api,types,ui,helpers,hooks,context}/`.
  `lib/api/index.ts` and `lib/types/index.ts` stay as the barrels that re-export
  them, so `from "@/lib/api"` keeps working. A primitive many features use stays
  in `lib/`; one that only a few use moves to the feature that uses it most.
  A component that grows past a few hundred lines is split into sub-components
  under a sibling `parts/` directory.
- **A backend router lives next to the service it exposes** —
  `services/cash_outs/routes.py` is the HTTP surface of
  `services/cash_outs/service.py`. `main.py` imports the routers straight from
  their service modules. Only the routers that have no domain service yet
  (`routers/auth.py` and the auth concerns it mounts) live in `routers/`.
- **A shared helper that more than one module uses lives in a LEAF module**
  (`dependencies.py`, `recalculate.py`, `activity.py`, `payloads.py`), and is
  resolved on the live module at call time when a test patches it. A concern
  module must not import another concern module: that adds a level to the
  dependency chain, which the `depth` metric counts.

### Late-bound dependencies

Some modules must read a collaborator through another module rather than importing
it directly, because the tests patch that collaborator on the *other* module:

- `mcp/courtpay_mcp/server.py:current_db()` — the MCP tool modules resolve the
  session through `sys.modules["courtpay_mcp.main"].get_db` at call time.
- `agents/courtpay_agents/telegram_bot/dependencies.py:deps` — the Telegram handler
  modules resolve the collaborators through
  `sys.modules["courtpay_agents.telegram_bot.handlers"]` at call time.

A static import in either place closes a dependency cycle. If you add a collaborator
to one of those packages, resolve it the same way, or the patch stops taking effect.

### Git staging — never sweep

`git add -A` and `git add .` are banned. They sweep unrelated work (other agents' in-progress changes, plans/reports from other sessions, build artifacts, secrets, large binaries) into one commit.

Always stage explicit paths. After staging, run `git diff --staged --name-only` and verify the list matches the work you actually did. If too much got staged, recover with `git restore --staged <path>` (or `.` to unstage all, preserving the working tree). Per-area detail lives in the relevant `CLAUDE.md` (e.g. `frontend/CLAUDE.md`).

### File naming

- TypeScript / Python / shell source files: kebab-case (`use-finance-actions.ts`, `bank-transfer.ts`, `build_and_push.sh`).
- React components: PascalCase exported names, but the file itself stays kebab-case (`MembersListView.tsx`, not `membersListView.tsx`).
- Hooks: kebab-case with `use-` prefix (`use-paginated-data.ts`).
- Tests: colocated `*.test.ts(x)` next to source, not in a sibling `__tests__/` directory unless the area already does so.

### Documenting changes

`docs/` is the canonical, agent-routed documentation tree; start from `docs/README.md`. Root files are entry points: `README.md` (product), `DEVELOPMENT.md` (setup pointer), `AGENTS.md` (this policy). A per-directory `EGM.md` carries only invariants/gotchas for that directory and points into `docs/`; do not duplicate a domain rule there. Stateful plans, audits and snapshots live in `plans/` and `docs/history/`, never in the authority path. When you change behavior, update the owning doc (one claim, one owner) rather than adding a new file.

### Pre-commit failures

If `pre-commit` blocks a commit because of pre-existing lint errors unrelated to your change, the work is still yours to land — bypass with `--no-verify` and note the pre-existing failures in the commit body. Never silently `--no-verify`; the commit message must record why.
