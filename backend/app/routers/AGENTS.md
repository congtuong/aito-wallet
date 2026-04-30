<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# Routers

## Purpose
FastAPI route modules that expose REST API endpoints. Each router handles a specific domain and delegates business logic to the corresponding service. Routers use dependency injection for database sessions (`get_db`), authentication (`get_current_user`), and tenant membership validation (`get_tenant_member`). All routes are included in `main.py` via `app.include_router()`.

## Key Files
| File | Description |
|------|-------------|
| `auth.py` | POST `/api/auth/register`, POST `/api/auth/login`, GET `/api/auth/me`, POST `/api/auth/refresh`, GET `/api/auth/me/bank-account`, PATCH `/api/auth/me/bank-account` |
| `tenants.py` | CRUD for tenants, POST join/leave by invite code, invite code management |
| `members.py` | CRUD for tenant members (ghost creation, link to user, edit profile) |
| `webhooks.py` | POST `/api/webhooks/{provider}/{tenant_id}` — receives external payment webhooks |
| `payments.py` | Manual payment CRUD, POST verify/reject endpoints |
| `cash_outs.py` | POST create, close, cancel, edit, delete cash outs with participant management |
| `notes.py` | Cash out notes CRUD (create, list, delete) |
| `transfers.py` | Peer-to-peer transfer CRUD, GET debt-summary endpoint, search query param, DELETE endpoint (admin only) |
| `recurring.py` | Recurring cash out CRUD, toggle active/inactive |
| `reports.py` | GET summary, monthly breakdown, debts, CSV export |
| `notifications.py` | GET list notifications (PaginatedResponse), PATCH mark single read, POST mark-all-read |
| `activity.py` | GET paginated audit trail with entity/action filters |
| `bank_configs.py` | CRUD for tenant bank configs: GET list, GET by id, POST create, PATCH update, DELETE. Also exports `bank_list_router` for GET /api/bank-list |
| `ghost.py` | Ghost member PIN auth: GET public members (no auth), POST verify PIN (returns restricted JWT), POST set PIN (phone verification), GET /me |

## For AI Agents

### Working In This Directory
- Each router file defines an `APIRouter` with a `prefix` and `tags` for OpenAPI grouping.
- Use `Depends(get_db)` for async DB session, `Depends(get_current_user)` for authenticated routes, `Depends(get_tenant_member)` for tenant-scoped routes.
- Routers should be thin: extract parameters, call service, return response. Business logic lives in `services/`.
- All new routers must be imported and included in `main.py`.
- Path parameters typically include `tenant_id: uuid.UUID` for multi-tenant scoping.

### Testing Requirements
- Test each router via the `async_client` fixture from `tests/conftest.py`.
- Include auth headers: `headers={"Authorization": f"Bearer {token}"}`.
- Test both success and error cases (404, 403, 422).

### Common Patterns
- **Route signature**: `async def create_cash_out(tenant_id: uuid.UUID, body: CashOutCreate, db: Annotated[AsyncSession, Depends(get_db)], member: Annotated[TenantMember, Depends(get_tenant_member)]):`
- **Service instantiation**: Create service instance per request: `svc = CashOutService(db)`.
- **Response wrapping**: Return Pydantic response models directly; FastAPI handles serialization.

## Dependencies

### Internal
- `../services/` — Domain services that routers delegate to
- `../schemas/` — Pydantic request/response models for validation
- `../shared/dependencies.py` — `get_current_user`, `get_tenant_member`
- `../database.py` — `get_db` session dependency

### External
- fastapi (APIRouter, Depends, HTTPException)

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
