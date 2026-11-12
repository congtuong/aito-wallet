# CourtPay Architecture Snapshot

## Overview
CourtPay is a multi-tenant badminton finance platform with five main runtime pieces:
- PostgreSQL database
- FastAPI backend API
- Next.js 16 frontend
- Agent runtime service
- MCP service

Nginx fronts the production-style stack, while local/dev compose files may also expose backend, frontend, and agent ports directly.

## Product Domains
- Authentication: register (email verification, 2-step wizard), login, Google OAuth, token refresh, password recovery
- Tenant creation, join (share-token atomic register+join), leave, and settings
- Tenant members: real user accounts, archive/restore, role management
- Cash outs, notes, and split strategies
- Payments, payment review, bank transfer support, and webhooks
- Transfers and settlement flows
- Recurring cash outs and recurring runner behavior
- Events with RSVP voting and conversion to cash outs
- Reports, debt summaries, and exports
- Tenant/global notifications and notification actions
- Bank configurations and bank-list support
- Public share-link landing and post-registration Telegram-link nudge
- Agent sessions and AI/copilot integrations

## Runtime Topology
### Compose services
- `db` — PostgreSQL 17
- `backend` — FastAPI on port `8000`
- `frontend` — Next.js on port `3000`
- `mcp` — MCP service on port `8002`
- `agents` — agent runtime on port `8001`
- `nginx` — reverse proxy on port `${NGINX_PORT:-80}`

### Service relationships
- `frontend` calls `backend` for product APIs and `agents` for AI surfaces.
- `agents` talks to `mcp` and the database.
- `mcp` talks to `backend` and shares auth-related environment configuration.
- `nginx` fronts backend, frontend, and agent traffic.

## Backend Structure
### Core modules
- `backend/courtpay/main.py` — FastAPI app, CORS, router registration, `/health`
- `backend/courtpay/config.py` — environment settings
- `backend/courtpay/database.py` — async engine and session dependency
- `backend/courtpay/auth/` — password hashing and JWT helpers
- `backend/courtpay/shared/` — repository, dependencies, activity logging

### Backend routers
Current routers registered in `backend/courtpay/main.py`:
- `auth`
- `webhooks`
- `payments`
- `tenants`
- `member_archive`
- `members`
- `cash_outs`
- `bank_configs`
- `bank_list_router`
- `transfers`
- `settlements`
- `notifications`
- `activity`
- `notes`
- `recurring`
- `reports`
- `agents`
- `events`
- `ical`

### Backend models
Key persisted entities include:
- `User`
- `Tenant`
- `TenantMember`
- `Payment`
- `CashOut`
- `CashOutNote`
- `Transfer`
- `Settlement`
- `RecurringCashOut`
- `Notification`
- `ActivityLog`
- `BankConfig`
- agent-related models under `models/agents.py`

### Backend service domains
- `agents`
- `auth`
- `cash_outs`
- `members`
- `notifications`
- `payments`
- `recurring`
- `reporting`
- `settlements`
- `tenants`
- `transfers`

Common patterns:
- Domain-oriented services
- Thin routers
- Shared repository + dependency layer
- Activity logging on mutating flows
- Multi-tenant enforcement through dependencies
- A service that outgrows one file is split into a **mixin per concern**, and the
  service class inherits them. The public methods stay available on the service
  class, so the import path does not change:
  - `cash_outs/` → `validation.py`, `line_items.py`, `shares.py`, `transfers.py`
  - `settlements/` → `batches.py`, `fifo.py`, `net_settlement.py`, `bank.py`,
    `queries.py`, `helpers.py`, `payloads.py`
  - `payments/` → `payment_webhooks.py`, `manual.py`, `reviews.py`, `qr.py`
- Sibling services are reached through a **port module** that resolves the target
  service by name (`services/{transfers,settlements,cash_outs}/port.py`), so the
  service layer does not depend on its siblings statically.

## Frontend Structure
### Route groups
- `(auth)` — login, registration (2-step email-code wizard), Google OAuth callback
- `(app)` — authenticated tenant app (dashboard, finance, members, events, settings, recurring, notifications, chat)
- `(public)` — public share-link landing and atomic register+join route

### Major frontend capabilities
- Tenant dashboard, finance, debts, members, recurring, settings, notifications, events, and chat
- Share-link onboarding: `/t/<id>/share` → `/register?share_token=…&tenant_id=…` → atomic register+join → `/t/<id>/telegram-link` → `/t/<id>/dashboard`
- Email verification with 6-digit code (auto-advance boxes, GSAP transitions, resend cooldown)
- Google OAuth via `ContinueWithGoogleButton` and `/oauth-callback`
- Typed API layer in `frontend/lib/api.ts`
- Locale/theme/auth providers via `components/AppProviders.tsx`
- Copilot and dynamic agent UI surfaces

## Onboarding Flow

The share-link path is the single entry point for new members. Members
may be linked to a real `User` account or be a ghost (PIN-only) — both
share the same share-token landing. Ghost auth is a light, fast PIN
login meant for casual players; the security model is rate-limit +
lockout + audit (see `docs/feature/share-onboarding.md`).

1. Admin copies a `/t/<id>/share?share_token=…&name=…` link from the group
   settings and sends it to a friend.
2. The recipient opens the link; the share landing validates the token
   and shows a brand panel plus a **"Join this group"** CTA (real-user
   path) and a secondary **"Open PIN"** link (ghost path).
3. **Real-user path** — tapping "Join this group" routes to
   `/register?share_token=…&tenant_id=…`, a 2-step wizard
   (name/email/password/PIN) → 6-digit email code (auto-advance,
   auto-submit). On successful verification the backend creates the
   user and attaches the membership atomically; the response carries
   `tenant_id` + `member_id`. If a matching ghost row exists on the
   same phone, the ghost row is **merged** into the new user (its
   `user_id` is set, `pin_hash` cleared, `auth_version` bumped) inside
   the same atomic transaction so the recipient's balance, transfers,
   and history carry over.
4. **Ghost path** — tapping "Open PIN" routes to
   `/t/<id>/share/pin?share_token=…&member_id=…`. The recipient enters
   the 6-digit PIN the admin shared out-of-band. Backend
   `POST /api/auth/ghost-login` validates the PIN, enforces 5/15min
   rate limit and 10/24h lockout, writes an audit row, and returns a
   short-lived JWT carrying `tenant_id` + `member_id` + `member_auth_version`
   (+ `sub=user_id` for linked real-user rows). The frontend routes to
   `/t/<id>/dashboard`. Linked real-user rows can also use this path
   as an alternate auth.
5. After either path the user lands on `/t/<id>/dashboard`. The
   real-user path optionally routes through
   `/t/<id>/telegram-link` first.

Direct signup (no share context) registers a user and pushes to
`/t/new` to create a first group.

### Ghost-portal security model

- 5 wrong PINs / 15 min per `(member_id, ip)` → `429 too_many_requests`
- 10 wrong PINs / 24 h per `member_id` → `423 locked`; the member's
  `pin_disabled_at` is set; admin must run `Reset PIN` to unlock
- bcrypt cost 12 for `pin_hash`
- Every attempt (success + failure variant) writes a `ghost_login`
  audit row
- JWT carries `auth_version`; bumping it on PIN change / clear /
  merge invalidates outstanding tokens on the next member-scoped
  request
- A PIN session is **member-scoped even for linked accounts**: the token
  carries `ghost: true` and resolves as that one membership. Account-wide
  routes (bank account, webhook secret, cross-tenant notification feed)
  reject it, and `POST /api/auth/refresh` re-mints the same scope. Linking
  an existing account is never admin-initiated — the person links it by
  registering/claiming the ghost row themselves.
- Admin-only **Reset PIN** endpoint
  (`POST /api/tenants/{tid}/members/{mid}/reset-pin`) generates a
  fresh 6-digit PIN, bumps `auth_version`, returns the plaintext PIN
  exactly once, and writes a `pin_reset` audit row. It refuses (409) a
  member that already has an account; that member sets their own PIN
  through `POST /api/tenants/{tid}/members/me/pin`.

## Validation Commands
### Backend
```bash
cd backend
uv run pytest
uv run pytest --cov=app --cov-report=term-missing
```

### Frontend
```bash
cd frontend
bun test
bun run lint
```

### MCP service
```bash
cd mcp
uv run pytest
uv run ruff check courtpay_mcp/
```

### Agents service
```bash
cd agents
uv run pytest
uv run ruff check courtpay_agents/
```

### Structural constraints
```bash
sentrux check .        # enforce the architectural rules
sentrux gate --save .  # record the Quality Signal baseline for this change
```
The rules live in `.sentrux/rules.toml` and encode the boundaries described in
`AGENTS.md`: an acyclic dependency graph, per-function complexity ceilings, the
routers → services → shared → schemas → models layering, and the isolation of
`mcp/` and `agents/` from `backend/`.

## MCP Service Structure
The MCP service exposes the group's finance operations as tools to an agent
runtime. It is an HTTP client of the backend, not a sibling package — it never
imports `backend/courtpay`.

- `mcp/courtpay_mcp/main.py` — HTTP app, health route, exception handlers. Imports
  the per-domain tool modules (that import is what registers the tools) and
  re-exports the tool functions.
- `mcp/courtpay_mcp/server.py` — the `MCPServer` instance and the session factory.
  Both live here so `main` and the tool modules can reach them without a cycle.
- `mcp/courtpay_mcp/tools/_register_<domain>.py` — one module per domain
  (activity, event, expense, member, note, notification, payment, recurring,
  report, settlement, transfer). Each holds the `@mcp.tool()` functions the
  model sees: their signature and docstring are the model's contract.
- `mcp/courtpay_mcp/tools/<domain>_tools.py` — the implementation behind each
  domain's tools. The three biggest are further split:
  `_expense_validation.py` / `_expense_members.py` / `_expense_shares.py`, and
  `_settlement_batches.py` / `_settlement_bank.py` / `_settlement_debts.py` /
  `_settlement_transfers.py`.
- `mcp/courtpay_mcp/tools/_authorization.py` — the shared
  "is the requester the creator or an admin/owner?" rule.

## Agents Service Structure
The agents service runs the AI agent over Telegram and the AG-UI surface. Like
the MCP service it is an HTTP client of the backend, never a sibling package.

- `agents/courtpay_agents/agent/` — the agent runtime: the factory, the execution
  loop, the interceptor, the reflection pass, the memory setup, the tools catalog.
- `agents/courtpay_agents/agent/agui/` — the AG-UI router, auth and event mapping.
- `agents/courtpay_agents/telegram_bot/` — the Telegram surface, split by concern:
  `handlers.py` (the façade), `session_commands.py`, `callbacks.py`, `messages.py`,
  `media.py`, `agent_run.py`, `agent_helpers.py`, `manual_commands.py` and the
  `_manual_*` modules behind it, plus `auth.py`, `event_commands.py`,
  `event_views.py`, `group_link.py`, `notifications.py` and `vietqr.py`.
- `agents/courtpay_agents/routers/` — the HTTP surface for the chat, the
  preferences, the Telegram link and the API keys.
- `agents/harness/`, `agents/scripts/`, `agents/evals/` — the evaluation harness
  and its scenarios.

## Reference Docs
- `README.md` — overview and quick start
- `DEVELOPMENT.md` — local workflow
- `backend/AGENTS.md` — backend-specific guidance
- `frontend/AGENTS.md` — frontend-specific guidance
