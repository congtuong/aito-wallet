<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-05-18 -->

# Routers

## Purpose
FastAPI route modules that expose CourtPay's HTTP API. Routers handle auth, ghost access, tenants, members, cash outs, notes, payments, bank configs, settlements, transfers, notifications, activity, reports, recurring flows, webhooks, and agent-facing endpoints.

## Key Files
| File | Description |
|------|-------------|
| `auth.py` | Authentication, current-user, refresh, and user bank-account endpoints |
| `ghost.py` | Public/ghost member routes including PIN verification and ghost `me` lookups |
| `tenants.py` | Tenant creation, listing, join/leave, and management |
| `members.py` | Tenant member CRUD and ghost-member-related management |
| `cash_outs.py` | Cash-out creation, detail, editing, status changes, and related actions |
| `notes.py` | Cash-out note CRUD |
| `payments.py` | Manual payment creation, review, and listing |
| `webhooks.py` | External payment webhook ingestion |
| `bank_configs.py` | Tenant bank-config CRUD plus exported bank-list router |
| `settlements.py` | Settlement-related endpoints |
| `transfers.py` | Transfer CRUD and debt-related helpers |
| `notifications.py` | Tenant/global notification listing and read actions |
| `activity.py` | Audit/activity feed endpoints |
| `reports.py` | Summary, debt, and export/report endpoints |
| `recurring.py` | Recurring cash-out CRUD and activation toggles |
| `agents.py` | Agent-session and AI-related API endpoints |

## For AI Agents

### Working In This Directory
- Import and register every new router in `app/main.py`.
- Keep HTTP parsing, dependency wiring, and response shaping here; keep domain rules in services.
- Tenant- and member-aware routes should reuse shared dependencies.
- Public ghost routes and authenticated routes have different access assumptions; do not mix them.
- If a router's contract changes, update the corresponding schemas and tests together.

### Testing Requirements
- Use `async_client` for router-level verification.
- Cover auth, permission, and tenant-boundary failures, not just happy paths.
- Add/update tests when route registration, response shape, or error semantics change.

### Common Patterns
- **`APIRouter` per domain**
- **`Depends(get_db)` for async DB sessions**
- **`Depends(get_current_user)` / tenant-member dependencies for access control**
- **Per-request service instantiation**

## Dependencies

### Internal
- `../schemas/` — request/response contracts
- `../services/` — business logic
- `../shared/dependencies.py` — auth and tenant-scoping helpers
- `../database.py` — DB session dependency

### External
- FastAPI
- SQLAlchemy async session types

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
