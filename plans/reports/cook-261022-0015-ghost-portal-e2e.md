---
title: "Ghost Portal — E2E Proof + Broken-Path Fixes — Cook Report"
date: 2026-10-22
plan: plans/261021-2255-ghost-portal-e2e
status: pass
---

# Ghost Portal — E2E Proof + Broken-Path Fixes

## Outcome

The ghost portal is proven end to end over real HTTP against the dev
stack, and the four break points that made it unusable are fixed. The
backend half of the portal had been restored in `13a01b6`, but the
frontend half could not complete a login: an anonymous visitor was
redirected away from the PIN page, and a guest session was wiped the
moment it touched a user-scoped endpoint.

## What the suite proves

`cd backend && uv run pytest e2e -q` → **12 passed**

| Journey | Proves |
|---------|--------|
| PIN login → member session | tokens issued; `/api/auth/me` reports `is_ghost=true` with the right `member_id`/`tenant_id`; `/api/tenants` lists only the guest's own tenant; `/api/tenants/{id}` resolves; the ghost refresh token rotates into a working pair; a member-scoped read succeeds |
| Failure modes | wrong PIN → 401 `invalid_pin`; 5 wrong → 429 `rate_limited`; archived → 403; no PIN → 400; foreign share token → 403 `invalid_share_token`; wrong PIN + foreign token → still 401 (no token-state leak); a disabled PIN → 423 `locked` |
| Register with `share_token` | code issued → read from the container log → claimed → `tenant_members` row exists → the new token lists the tenant; a ghost with the same phone is **merged** (row gets the new `user_id`, PIN cleared, no duplicate row) |
| Admin reset PIN | new plaintext PIN returned; `auth_version` bumped; the outstanding ghost token is rejected with 401 "Member session invalidated"; the new PIN opens a fresh session |

## Defects found and fixed

| # | Defect | Fix |
|---|--------|-----|
| 1 | `frontend/middleware.ts` gated every `/t/*` path except the share landing, so an anonymous visitor could never open `/t/{id}/share/pin` | the PIN path is exempt from the token-cookie gate |
| 2 | A guest JWT has `sub=member_id`; `GET /api/auth/me` and `POST /api/auth/refresh` looked up a `users` row → 401 / crash → the frontend cleared the token and bounced to `/login` | new `SessionContext` + `get_session_context` dependency resolves a user **or** a ghost member; `/auth/me` describes the member row; `/auth/refresh` rotates a ghost pair (new `AuthService._refresh_ghost`) |
| 3 | `GET /api/tenants` required a user → the app shell could not resolve the tenant for a guest | both tenant endpoints accept a guest session and return its own tenant only |
| 4 | Nothing in the UI produced a per-member PIN link, so the guest had to paste a member id by hand | `frontend/lib/helpers/member-pin-link.ts` builds it; a copy action in the member row ships it; the PIN page pre-fills `?member_id=` |
| 5 | `POST /api/auth/ghost-login` accepted **any** `share_token` — rotating the token did not invalidate PIN login, and the session was not bound to a tenant | the token must equal the member's tenant token, checked **after** the PIN so a caller without the PIN cannot probe member ids |
| 6 | The route built a **fresh in-memory cache per request**, so the rate-limit window and the lockout counter never carried over — the limits were dead in production | the route hands the service the shared `RedisCacheService` (the same one the rest of the API uses) |
| 7 | The limiter keyed on the socket peer — the nginx container — so every visitor of a tenant counted as one client: the per-IP window collapsed into a per-member window, the audit rows all carried the proxy address, and the 24-hour lockout was unreachable | `backend/app/shared/client_ip.py` reads the real client from `X-Forwarded-For`, but only when the peer is inside `TRUSTED_PROXY_CIDRS`; a header from an untrusted peer is ignored |
| 8 | `RedisCacheService` swallowed every error, so a Redis outage turned the limiter into a no-op — the control vanished exactly under stress | `RedisCacheService(strict=True)` raises `CacheUnavailableError`; the route answers `503 rate_limiter_unavailable` |
| 9 | The request ends with an error and the session rolls back on exceptions — so the account-lockout flag **and** the audit row of the failed attempt were discarded. A member that was "locked out" was not locked in the database, and a brute-force attempt left no trace | the route commits the service's flushed state before raising the HTTP error |

Fix 5 changes a contract: a tenant with **no** share token has no public
door, so PIN login is refused for its members until an admin mints one.

## Verification

| Suite | Command | Result |
|-------|---------|--------|
| Backend unit + integration | `cd backend && uv run pytest -q` | 513 passed (e2e not collected) |
| Live-stack e2e | `cd backend && uv run pytest e2e -q` | 13 passed |
| Frontend | `cd frontend && bun test` | 372 passed, 0 failed |
| Frontend lint | `cd frontend && bun run lint` | 0 errors (84 pre-existing warnings) |
| Frontend build | `cd frontend && bun run build` | success |

## Trust boundary

`TRUSTED_PROXY_CIDRS` (default `10.0.0.0/8,172.16.0.0/12,192.168.0.0/16`)
lists the networks whose requests may carry a forwarded header. In the
compose setups the API is only reachable through nginx, so the private
ranges are the trust boundary; an empty value trusts nobody. A header
written by a peer outside those networks is ignored, so a client cannot
forge an address to slip past the limiter or to lock out a victim
member.

## New operational pieces

- `docker-compose.e2e.yml` — dev-stack override for the e2e run: publishes
  Postgres on 5436 (host port 5433 is taken by another project's container
  on this machine) and sets `EMAIL_LOG_CODES=true` so the backend and the
  worker print the email verification code to their logs. The e2e suite
  reads the code from there instead of a real mailbox.
- `EMAIL_LOG_CODES` (backend setting, default off) — logs the code at
  generation (backend) and at dispatch (worker).

## Open items

- **No browser-level run.** The decision was the backend API e2e suite
  instead of browser automation, so the share link → PIN → dashboard path
  is proven at the HTTP level and the middleware gate is proven by unit
  test — not by a real Chrome.
