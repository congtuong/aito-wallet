<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-05-18 -->

# Services

## Purpose
Domain-oriented business logic for CourtPay. Services implement the rules behind auth, tenant membership, ghost-member linking, cash outs, payment ingestion/review, notifications, recurring behavior, reports, transfers, and related workflows.

## Key Files
| File | Description |
|------|-------------|
| `__init__.py` | Service package init |

## Subdirectories
| Directory | Purpose |
|-----------|---------|
| `agents/` | Agent-session and AI-related backend workflows |
| `auth/` | Register/login flows and user-to-ghost-member linking |
| `tenants/` | Tenant lifecycle and invite-code flows |
| `members/` | Member CRUD, ghost-member creation, and balance-related member operations |
| `payments/` | Payment parsing/orchestration, review flows, and bank-transfer helpers |
| `cash_outs/` | Cash-out lifecycle, split strategies, and note-adjacent finance logic |
| `notifications/` | Notification orchestration and action handling |
| `recurring/` | Recurring cash-out logic and runner-related behavior |
| `reporting/` | Summaries, debt views, and export/report helpers |
| `settlements/` | Settlement calculation and settlement-flow business logic |
| `transfers/` | Peer-to-peer transfers and related balance effects |

A domain's HTTP surface lives with it: `services/<domain>/routes.py` defines the
FastAPI router for that domain's service. `courtpay/routers/<domain>.py` is a thin
shim that re-exports it, so the old import path keeps working.

## For AI Agents

### Working In This Directory
- Services are the source of truth for business rules; routers should delegate into them.
- Reuse shared repository and activity helpers rather than duplicating DB plumbing.
- Changes that affect balances, ghost-member linking, or multi-tenant access usually need extra verification.
- Keep domain boundaries clear even when flows touch multiple concepts.
- **Cross-service calls go through a port, not a sibling service.** When one service needs a narrow capability from another, add a `port.py` next to the owning service that exposes just that capability. The port resolves the target service **by name** via `importlib.import_module(...)`, never via a static `from ... import ...` — a static import registers as a dependency edge and puts the whole target service on the caller's import path. See `transfers/port.py`, `settlements/port.py`, `cash_outs/port.py`.

### Testing Requirements
- Service changes should be covered directly with backend tests, not only through routers.
- If a service exposes strategy or parser behavior, test that behavior independently.
- Regression-test permission-sensitive and state-transition-sensitive logic.

### Common Patterns
- **Per-domain folders**
- **AsyncSession-backed service classes**
- **Repository-based persistence access**
- **Activity logging on mutating operations**
- **Domain-specific strategy/parser abstractions where needed**

## Dependencies

### Internal
- `../models/` — ORM models
- `../shared/repository.py` — shared persistence helper
- `../shared/activity.py` — audit logging
- `../auth/` — password and token helpers for auth flows

### External
- SQLAlchemy
- uuid

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
