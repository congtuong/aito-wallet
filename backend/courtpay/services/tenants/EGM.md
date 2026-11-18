# courtpay/services/tenants

> Domain rules: `docs/domain/members-auth.md`. This file owns this package's
> symbols and local traps only.

## Overview

Tenant lifecycle: creating a group, joining it with an invite code (and
optionally a PIN), leaving, deleting, and the tenant-level share token and
Telegram group linkage. The tenant is the unit of multi-tenancy — every
finance row in the system is scoped by its `tenant_id`.

## Interface

### `routes.py` — router prefix `/api/tenants`, tag `tenants`

- `POST /api/tenants` → `TenantResponse` (201) — create a tenant; the creator becomes the owner. Gated by `requires_verified_email` so only verified users can spin up new tenants (keeps onboarding spam cheap).
- `GET /api/tenants` → `list[TenantListResponse]` — the tenants the current user is a member of. `invite_code` is intentionally **not** returned.
- `GET /api/tenants/{tenant_id}` → `TenantResponse`.
- `PATCH /api/tenants/{tenant_id}` → `TenantResponse` — only admins/owners.
- `POST /api/tenants/join` → `TenantResponse` (201) — join a tenant using an invite code and an optional PIN, with 10-attempt rate limiting.
- `POST /api/tenants/{tenant_id}/pin` → `TenantResponse` — set or update the invite PIN (admins/owners only).
- `DELETE /api/tenants/{tenant_id}/pin` → `TenantResponse` — remove the invite PIN (admins/owners only).
- `DELETE /api/tenants/{tenant_id}/leave` — 204.
- `DELETE /api/tenants/{tenant_id}` — 204 — only the owner may delete the tenant.
- `POST /api/tenants/{tenant_id}/telegram/group-link-token` → `TenantGroupLinkTokenResponse` (201) — generate a single-use 10-minute token for `/link_group` in Telegram. Owner/admin only.

### `service.py`

- `TenantService`
  - `create(...)`, `join(...)`, `set_pin(...)`, `remove_pin(...)`
  - `list_for_user(...)`, `leave(...)`, `update(...)`, `delete(...)`
- `_tenant_by_invite_code` — look up a tenant by its invite code.
- `_tenant_by_share_token` — look up a tenant by id and validate its share token.
- `_assert_can_manage_pin` — raise unless the member may manage the tenant's invite PIN.

### `rate_limit.py`

- `JoinRateLimiter`
  - `check_and_increment(user_id) -> tuple[bool, int]` — whether the user may try again, and how many attempts remain.
  - `reset(user_id) -> None`

## Invariants

- **Creating a tenant requires a verified email.** The creator becomes the
  owner.
- **`invite_code` is never exposed in a list response.** Anyone with a valid
  session can call the list endpoint, so exposing every tenant's invite code
  there would leak it; only the single-tenant GET returns it.
- **A PIN-protected tenant refuses a join without the PIN.** The failure is
  the `PinRequiredError` discriminator, mapped to HTTP 400 `pin_required`.
- **Joining is rate limited.** The join attempt counter is capped at 10
  attempts; the limiter resets on a successful join.
- **Only an admin/owner may set, change or remove the tenant invite PIN.**
  A regular member cannot weaken the group's entry gate.
- **Only the owner may delete the tenant** (enforced in the service, not
  the router).
- **The Telegram group-link token is single-use and expires in 10
  minutes.** It is consumed by the bot's `/link_group` command.

## Side Effects

- Database reads and writes on `tenants` and `tenant_members`.
- Does not mint or rotate the tenant's `share_token`; a new tenant starts
  with a NULL share token. Rotation, and the `share_token.rotated` audit
  row, live in the events package (see `../events/EGM.md`).
- The join rate limiter writes through the shared cache (Redis in
  production) — the counter must survive across processes.

## Verification

- Run: `cd backend && uv run pytest`
