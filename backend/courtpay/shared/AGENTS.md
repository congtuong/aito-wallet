<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# Shared

## Purpose
Cross-cutting infrastructure used by all layers of the application. Provides the generic repository pattern (Protocol + SQLAlchemy implementation), FastAPI dependency injection functions for authentication and tenant membership, and the activity logging utility for audit trail. These are foundational modules that services and routers depend on.

## Key Files
| File | Description |
|------|-------------|
| `repository.py` | `RepositoryProtocol[ModelType]` — `typing.Protocol` with `get_by_id`, `get_all`, `create`, `update`, `delete`. `SQLAlchemyRepository` — concrete generic implementation using `AsyncSession`. Uses `@runtime_checkable` decorator |
| `dependencies.py` | `get_current_user(credentials, db)` — extracts JWT from Bearer token, returns `User`. `get_tenant_member(tenant_id, user, db)` — looks up `TenantMember` for the authenticated user in a specific tenant, raises 403 if not a member |
| `activity.py` | `log_activity(session, tenant_id, member_id, action, entity_type, entity_id, changes=None)` — creates an `ActivityLog` record. Called by all mutating service operations |
| `http_errors.py` | `unauthorized(detail)` / `not_authenticated()` — the 401 builders shared by the JWT dependency layer, the service-auth layer and the router-level dependencies |
| `email.py` | `send_email_blocking(message)` — the SMTP transport (TLS + optional login) every sender goes through, wrapped in `asyncio.to_thread` by its callers |
| `__init__.py` | Package init |

## For AI Agents

### Working In This Directory
- `RepositoryProtocol` enables mocking in tests — any object with the same method signatures satisfies the protocol.
- `SQLAlchemyRepository` uses `session.flush()` (not `commit`) — the `get_db()` generator in `database.py` handles commit/rollback.
- `get_current_user` uses `HTTPBearer` security scheme and raises 401 for invalid/missing tokens.
- `get_tenant_member` is a compound dependency that requires both `tenant_id` path parameter and `get_current_user`.
- `log_activity` creates and flushes an `ActivityLog` but does not commit — the caller's session lifecycle handles that.

### Testing Requirements
- Test `SQLAlchemyRepository` through service tests (it is tested indirectly via 20+ test files).
- `get_current_user` and `get_tenant_member` are tested via `async_client` integration tests.
- `log_activity` is verified in integration tests that check the activity log after mutations.

### Common Patterns
- **Repository instantiation**: `repo = SQLAlchemyRepository(Model, session)` — then use `await repo.get_all(tenant_id=tenant_id)`.
- **Dependency chain**: Router -> `Depends(get_current_user)` -> `Depends(get_tenant_member)` -> service call.
- **Activity logging in services**: `await log_activity(self.db, tenant_id, member.id, "created", "cash_out", cash_out.id, changes={"field": "value"})`.

## Dependencies

### Internal
- `../models/base.py` — `Base` class for generic repository type bound
- `../models/user.py` — `User` model for `get_current_user`
- `../models/tenant_member.py` — `TenantMember` model for `get_tenant_member`
- `../models/activity_log.py` — `ActivityLog` model for `log_activity`
- `../auth/jwt.py` — `verify_token` for authentication
- `../database.py` — `get_db` session dependency

### External
- fastapi (Depends, HTTPException)
- sqlalchemy (AsyncSession, select)
- uuid

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
