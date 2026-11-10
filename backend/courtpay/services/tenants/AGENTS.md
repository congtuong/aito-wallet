<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# Tenants Service

## Purpose
Manages the core multi-tenant lifecycle: creating badminton groups (tenants), generating and validating invite codes, joining and leaving tenants. When a user creates a tenant, they become the owner member. When a user joins via invite code, they become a regular member. This service is foundational — other domains depend on tenant membership for authorization.

## Key Files
| File | Description |
|------|-------------|
| `service.py` | `TenantService` — `create(name, user_id)` (creates Tenant + owner TenantMember), `join(tenant_id, invite_code, user_id)` (validates code, creates member TenantMember), `leave(tenant_id, user_id)`, CRUD operations, invite code generation/regeneration |
| `routes.py` | The FastAPI router for this service — the HTTP surface of `TenantService`. `courtpay/routers/tenants.py` re-exports it as a shim |
| `__init__.py` | Package init |

## For AI Agents

### Working In This Directory
- **Tenant creation**: Creates a `Tenant` record with a generated `invite_code`, then creates a `TenantMember` with `role="owner"` linking the creating user.
- **Join flow**: Look up tenant by `invite_code` -> check user is not already a member -> take over the member's own row if there is one -> otherwise create `TenantMember` with `role="member"`.
- **Ghost takeover**: a member who signed in with a PIN at the group's shared link has a row waiting for them. The join takes it over instead of creating a second row beside it: first by the phone or email the account carries (`_merge_ghost_for_identity`; phone and email pointing at different ghosts is refused as ambiguous), and when the caller presents the access token the PIN sign-in minted, by that exact row (`_merge_ghost_by_id`) — the only way to reach a row with neither contact. The handover clears the PIN and bumps `auth_version`, so the old ghost session stops working.
- **Leave flow**: Remove the `TenantMember` record. May need to handle balance settlement (currently the member is simply removed).
- **Invite code**: Generated at tenant creation. Can be regenerated for security.
- No `protocols.py` — tenant operations are straightforward CRUD with no pluggable strategies.

### Testing Requirements
- Test tenant creation (verify owner membership).
- Test join with valid and invalid invite codes.
- Test join when already a member.
- Test leave and re-join scenarios.
- Test multi-tenant isolation.
- See `tests/test_tenants.py`, `tests/test_tenant_isolation.py`.

### Common Patterns
- **Owner creation**: `tenant = repo.create(name=name, invite_code=generate_code()); member_repo.create(tenant_id=tenant.id, user_id=user_id, role="owner", balance=0)`.
- **Invite code lookup**: `tenants = await repo.get_all(invite_code=code)` — invite codes are unique.
- **Membership check**: Query `TenantMember` with `tenant_id` and `user_id` to verify membership.

## Dependencies

### Internal
- `../../models/tenant.py` — `Tenant` model
- `../../models/tenant_member.py` — `TenantMember` model
- `../../shared/repository.py` — `SQLAlchemyRepository`
- `../../shared/activity.py` — `log_activity()`

### External
- sqlalchemy (AsyncSession)
- uuid
- secrets or random (for invite code generation)

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
