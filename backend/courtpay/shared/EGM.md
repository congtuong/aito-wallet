# courtpay/shared

## Overview

Infrastructure that every bounded context depends on: the SQLAlchemy
repository, the FastAPI authentication dependencies, the service-to-service
auth path used by the MCP server, the client-IP resolver that runs behind
nginx, the audit-log writer, the SMTP transport, HTTP error builders, and the
timestamp helpers that keep Postgres and SQLite comparable.

## Interface

### `repository.py`

- `RepositoryProtocol` — Runtime-checkable `Protocol[ModelType]` with `get_by_id`, `get_all`, `create`, `update`, `delete`, `get_paginated`.
- `SQLAlchemyRepository` — Concrete repository over one model class and one `AsyncSession`.
  - `get_by_id(id) -> ModelType | None`
  - `get_all(**filters) -> list[ModelType]`
  - `create(**kwargs) -> ModelType`
  - `update(id, **kwargs) -> ModelType | None`
  - `delete(id) -> bool`
  - `get_paginated(stmt=None, page=1, page_size=20, **filters) -> tuple[list[ModelType], int]`

### `roles.py`

- `STAFF_ROLES`, `is_staff(role)` — the one admin test, mirrored by
  `frontend/lib/helpers/roles.ts` (a test fails when the two drift).

### `locks.py`

- `lock_pair(session, tenant_id, first, second)` — the PostgreSQL advisory lock
  every writer of a member pair takes first (no-op on SQLite). Ordering:
  pair → settlement batch → transfers → action token.

### `dependencies.py`

- `SessionContext` — Resolved caller identity for a bearer token. Exactly one of `user` (real user) or `member` (ghost member with no `users` row) is set; `payload` holds the decoded token. Exposes the `is_ghost` property.
- `get_session_context(...)` — Resolve the caller as either a real user or a ghost member. A real-user JWT (`sub=user_id`) must match the live row's `password_version`; a ghost JWT (`sub=member_id`, `tenant_id`, `member_auth_version`) must match the member's tenant and its live auth version.
- `get_current_user(...)` — Extract and validate the `User` from the bearer token.
- `get_tenant_member(tenant_id, ...)` — Resolve the caller's `TenantMember` for a tenant. Service-auth is checked first, then the JWT path.
- `get_admin_member(tenant_id, ...)` — Ensure the member has the `admin` or `owner` role.
- `get_member_or_user(tenant_id, ...)` — Resolve the caller's member row from either a real-user JWT or a ghost JWT.
- `security` — the mandatory `HTTPBearer()` dependency.
- `optional_security` — `HTTPBearer(auto_error=False)` dependency used by the paths that accept an absent credential (the service-auth path carries no user JWT).

### `service_auth.py`

- `resolve_service_member(request, db, tenant_id) -> TenantMember | None` — Resolve the acting member for an internal service call, re-reading the member row from `db`. Returns `None` when the request is not a service call, so the caller falls back to the JWT path.
- The three request headers (`SERVICE_KEY_HEADER`, `ACTOR_TENANT_HEADER`, `ACTOR_MEMBER_HEADER`) are declared here.

### `client_ip.py`

- `resolve_client_ip(request) -> str` — Return the address of the real client behind the ingress. nginx writes the resolved address to `X-Client-IP` and stamps the shared secret in `X-Proxy-Auth`; the header is honoured only when the secret matches `PROXY_AUTH_TOKEN` (and, when configured, the socket peer is in `TRUSTED_PROXY_CIDRS`). Everything else — including `X-Forwarded-For` — falls back to the socket peer. With no secret configured it fails closed.
- `trusted_proxy_networks()` — Parse the optional `TRUSTED_PROXY_CIDRS` gate into a list of networks.

`X-Forwarded-For` is never used for identity: it is a client-controlled chain, and walking it can reach an attacker-written address when the appended hop (a Docker gateway, a CDN) is itself in a trusted range.

### `activity.py`

- `log_activity(session, tenant_id, member_id, action, ...) -> None` — Append one audit row for a tenant member.

### `email.py`

- `send_email_blocking(message) -> None` — Deliver an SMTP message. Blocking — call it off the event loop.

### `http_errors.py`

- `unauthorized(...)` — Build the 401 raised when the caller's credentials are rejected.
- `not_authenticated(...)` — Build the 401 raised when no credential was presented at all (carries `WWW-Authenticate`).

### `time.py`

- `now_utc()` — Current time as tz-aware UTC. Use for writes to `DateTime(timezone=True)` columns and for ISO/iCal serialization.
- `now_naive_utc()` — Current time as tz-naive UTC. Use for in-Python compares against column values read back naive.
- `to_naive_utc(value)` — Drop tzinfo from a column value so it can be compared to `now_naive_utc()` on either backend; returns `None` for `None`.

## API envelope

Every JSON response under `/api` wears one envelope (`courtpay/shared/envelope.py`):

- success: `{"ok": true, "data": <payload>}`
- failure: `{"ok": false, "error": {"code": <discriminator>, "message": <sentence>, "fields": [..]}}`

`error.code` is the old `detail` string (`email_taken`, `pin_required`, `email_not_verified`, …);
422 validation failures use `code="validation_error"` and put the per-field list in `fields`.
The envelope is applied at the HTTP boundary — one middleware for successes, one set of
exception handlers for failures — so route handlers keep returning their own models.

Excluded: paths outside `/api` (`/health`, `/openapi.json`), non-JSON bodies
(`text/calendar` for the iCal feed, files), `204`/`304`, and `/api/webhooks/**`.
The last one is a provider-owned contract: SePay counts a delivery as delivered only when
the body is exactly `{"success": true}`, so wrapping it turned every real transaction into a
failed delivery while the test suite (which unwraps `Response.json`) stayed green. The route
is pinned by `tests/test_sepay_webhook_contract.py` via `raw_json`.

The frontend transport (`frontend/lib/api/http.ts`) unwraps `data` and throws
`ApiError(status, message, code)`, so call sites deal in payloads, not envelopes.

## Invariants

- **Tenant isolation.** Every dependency that resolves a member scopes the
  lookup to `tenant_id`. A token whose `tenant_id` claim points at another
  tenant is rejected; a real-user token that carries no `tenant_id` claim at
  all is accepted (a multi-tenant user), but one that carries a *wrong*
  claim is not.
- **Service auth is checked before the JWT path.** A request bearing
  `X-Service-Key` is treated as an internal call: the key is compared in
  constant time, the claimed tenant must match the route's tenant, and the
  acting member is re-read from the database rather than trusted from the
  header.
- **`SessionContext` holds exactly one identity.** A session is either a real
  user or a ghost member, never both and never neither.
- **`get_db` owns the transaction.** The session is committed after a
  successful yield, rolled back on any exception, and post-commit tasks
  queued in `session.info["post_commit_tasks"]` run *after* the commit.
- **`get_db` is declared with `scope="function"` everywhere.** FastAPI's
  default request scope tears dependencies down after the response has been
  sent; a client refetching right after a write would then race the commit and
  render stale data. Function scope closes the generator — commit included —
  after the handler builds the response and before it goes out.
- **Timestamps are compared through the helpers.** Postgres returns tz-aware
  datetimes, SQLite returns naive ones; `now_naive_utc` / `to_naive_utc`
  normalize before any comparison.
- **The client IP is only taken from `X-Client-IP` when `X-Proxy-Auth`
  matches `PROXY_AUTH_TOKEN`.** `X-Forwarded-For` is never trusted. An empty
  token fails closed: the socket peer is used, even behind nginx.
- `TRUSTED_PROXY_CIDRS` is an optional second gate, not the primary anchor;
  it exists for deployments that want to pin the proxy network as well.

## Side Effects

- Database reads and writes through `SQLAlchemyRepository` (flush only — the
  caller's session owns the commit).
- Redis reads/writes are **not** performed here, but the cache-backed paths
  that consume `resolve_client_ip` do key on the returned address.
- SMTP delivery through `send_email_blocking` (blocking; callers wrap it in
  `asyncio.to_thread`).
- Appends `activity_logs` rows via `log_activity` — appended, not committed;
  the caller's session lifecycle owns the transaction.

## Verification

- Run: `cd backend && uv run pytest`
