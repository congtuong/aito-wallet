<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-05-18 -->

# Routers

## Purpose
FastAPI route modules that expose CourtPay's HTTP API. A router lives next to the
service it exposes — `services/cash_outs/routes.py` is the HTTP surface of
`services/cash_outs/service.py`. Only the routers that have no domain service
yet live here; everything else is imported by `main.py` straight from its
service module.

## Key Files
| File | Description |
|------|-------------|
| `auth.py` | Authentication, current-user, refresh, and user bank-account endpoints; mounts the grouped concerns |
| `auth_dependencies.py` | The FastAPI dependencies and token helpers the auth routers share |
| `oauth.py` | Google OAuth login and callback |
| `registration.py` | Email-verification registration flow |
| `password.py` | Password change and reset |
| `profile.py` | Current-user profile endpoints |

`auth.py` mounts the four grouped concerns (`registration`, `password`,
`profile`, `oauth`); the ghost-member routes live in
`services/auth/ghost_login.py` and are mounted from `auth.py`.

## For AI Agents

### Working In This Directory
- Import and register every new router in `courtpay/main.py`.
- Keep HTTP parsing, dependency wiring, and response shaping here; keep domain rules in services.
- Tenant- and member-aware routes should reuse shared dependencies.
- Public ghost routes and authenticated routes have different access assumptions; do not mix them.
- If a router's contract changes, update the corresponding schemas and tests together.
- **A new router goes next to its service**, at `services/<domain>/routes.py`. Add a
  shim here only so the old import path keeps working.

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
