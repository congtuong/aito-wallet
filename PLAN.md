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
- Authentication and token refresh
- Tenant creation, join, leave, and settings
- Tenant members, including ghost members without `user_id`
- Cash outs, notes, and split strategies
- Payments, payment review, bank transfer support, and webhooks
- Transfers and settlement flows
- Recurring cash outs and recurring runner behavior
- Reports, debt summaries, and exports
- Tenant/global notifications and notification actions
- Bank configurations and bank-list support
- Ghost-member public share portal and quick sign-up upgrade flow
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
- `ghost`
- `payments`
- `tenants`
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
- `(auth)` — login and registration
- `(app)` — authenticated tenant app
- `(public)` — public ghost-member share flows

### Major frontend capabilities
- Tenant dashboard, finance, debts, members, recurring, settings, notifications, and chat
- Ghost dashboard with PIN-based access and quick sign-up CTA
- Typed API layer in `frontend/lib/api.ts`
- Locale/theme/auth providers via `components/AppProviders.tsx`
- Copilot and dynamic agent UI surfaces

## Ghost-Member Flow
1. A tenant member may exist without a linked `user_id`.
2. The share portal authenticates that member through the ghost/PIN flow.
3. The ghost dashboard exposes finance visibility plus upgrade CTAs.
4. Registration creates a real user and auto-links matching ghost memberships by phone.
5. The user is redirected into the authenticated tenant experience.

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
