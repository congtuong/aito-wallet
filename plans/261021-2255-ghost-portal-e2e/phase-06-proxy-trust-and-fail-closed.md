---
title: "Phase 06 — Proxy trust, fail-closed limiter, durable lockout"
phase: 06
status: done
depends_on: [phase-02, phase-03]
---

# Phase 06 — Proxy trust, fail-closed limiter, durable lockout

## Goal
Make the rate limiter mean what it says: attribute attempts to the real
client, refuse to stop limiting when the cache is down, and keep the
state a failed attempt produces.

## Defects fixed

| # | Defect | Fix |
|---|--------|-----|
| 7 | The limiter keyed on the socket peer — the nginx container — so every visitor of a tenant counted as one client. The per-IP window collapsed into a per-member window, the audit rows all carried the proxy address, and the 24-hour lockout (which needs attempts from distinct addresses) was unreachable | `backend/app/shared/client_ip.py` resolves the real client from `X-Forwarded-For`, but only when the peer is inside `TRUSTED_PROXY_CIDRS`; the chain is walked from the right and the first untrusted address wins. A header from an untrusted peer is ignored |
| 8 | `RedisCacheService` swallowed every error, so a Redis outage turned the rate limiter into a no-op — the control vanished exactly under stress | `RedisCacheService(strict=True)` raises `CacheUnavailableError`; the ghost-login route uses it and answers `503 rate_limiter_unavailable` |
| 9 | The request ends with an error (401/403/423/429), and the session dependency rolls back on exceptions — so the account-lockout flag **and** the audit row of the failed attempt were discarded | the route commits the service's flushed state before raising the HTTP error |

Defect 9 means the audit trail of a brute-force attempt was empty and a
member that was locked out was not actually locked in the database — the
lock only existed in the cache window.

## Files
- `backend/app/shared/client_ip.py` (new)
- `backend/app/config.py` — `TRUSTED_PROXY_CIDRS`
- `backend/app/services/cache/service.py` — `CacheUnavailableError`, strict mode
- `backend/app/routers/auth.py` — real client IP, strict cache, commit on failure
- `backend/tests/test_client_ip.py` (new, 12 tests)
- `backend/tests/test_cache_strict.py` (new, 4 tests)
- `backend/e2e/test_ghost_login_failures.py` — the lockout journey is reachable again (10 wrong PINs from 10 different client addresses → `423 locked` + `pin_disabled_at` persisted), plus the audit-row assertion
- `backend/e2e/support.py` — `ghost_login_outcomes()` helper
- `frontend/.../share/pin/page.tsx` + i18n (en, vi) — friendly copy for `503 rate_limiter_unavailable`

## Validation
| Suite | Result |
|-------|--------|
| `cd backend && uv run pytest -q` | 513 passed |
| `cd backend && uv run pytest e2e -q` | 13 passed |
| `cd frontend && bun test` | 372 passed, 0 failed |
| `cd frontend && bun run lint` | 0 errors |

## Configuration
`TRUSTED_PROXY_CIDRS` (default `10.0.0.0/8,172.16.0.0/12,192.168.0.0/16`)
lists the networks whose requests may carry a forwarded header. In
compose the API is only reachable through nginx, so the private ranges
are the trust boundary. An empty value trusts nobody.
