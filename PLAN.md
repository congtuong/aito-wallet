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
- `backend/app/main.py` — FastAPI app, CORS, router registration, `/health`
- `backend/app/config.py` — environment settings
- `backend/app/database.py` — async engine and session dependency
- `backend/app/auth/` — password hashing and JWT helpers
- `backend/app/shared/` — repository, dependencies, activity logging

### Backend routers
Current routers registered in `backend/app/main.py`:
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
- Admin-only **Reset PIN** endpoint
  (`POST /api/tenants/{tid}/members/{mid}/reset-pin`) generates a
  fresh 6-digit PIN, bumps `auth_version`, returns the plaintext PIN
  exactly once, and writes a `pin_reset` audit row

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

## Reference Docs
- `README.md` — overview and quick start
- `DEVELOPMENT.md` — local workflow
- `backend/AGENTS.md` — backend-specific guidance
- `frontend/AGENTS.md` — frontend-specific guidance
