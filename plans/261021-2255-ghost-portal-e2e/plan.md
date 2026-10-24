---
title: "Ghost Portal — E2E Proof + Broken-Path Fixes"
description: "Backend API e2e suite over the docker dev stack proving the four ghost journeys, plus fixes for the four break points that currently make the ghost portal unusable end to end."
type: feature
priority: P1
effort: 6h
status: done
created: 2026-10-21
branch: main
tags: [e2e, ghost, share-portal, pin-login, docker-compose]
---

# Ghost Portal — E2E Proof + Broken-Path Fixes

## Outcome

A repeatable command proves the ghost portal works end to end against the
running dev stack, and the four break points that make it unusable today
are fixed:

1. Anonymous visitor can reach `/t/{id}/share/pin` (middleware no longer
   redirects to `/login`).
2. A ghost PIN session survives into the app shell — `GET /api/auth/me` and
   `GET /api/tenants` accept a ghost JWT, so the frontend stops wiping the
   token and bouncing to `/login`.
3. Admin can copy a per-member PIN link (`/t/{id}/share/pin?share_token=…&member_id=…`).
4. `POST /api/auth/ghost-login` validates `share_token` against the
   member's tenant, so a token from another tenant cannot be used.

## Evidence (code read, 2026-10-21)

| # | Break | Location | Effect |
|---|-------|----------|--------|
| 1 | Auth gating covers every `/t/*` except the share landing | `frontend/middleware.ts:47` | anonymous visitor clicking "Sign in with PIN" is redirected to `/login`; the PIN page is unreachable |
| 2 | `GET /api/auth/me` uses `get_current_user` (User lookup by `sub`); ghost JWT `sub=member_id` | `backend/app/routers/auth.py:373`, `frontend/lib/context/auth.tsx:72` | `me()` → 401 → tokens wiped, `user=null` → `app/(app)/layout.tsx:79` pushes `/login` |
| 3 | `GET /api/tenants` uses `get_current_user` | `backend/app/routers/tenants.py:53` | ghost gets 401; app shell cannot resolve tenant list (`frontend/app/(app)/layout.tsx:85`) |
| 4 | `share_token` is accepted but never verified | `backend/app/services/auth/ghost_login.py:153`, `backend/app/schemas/auth.py:87` | any string works; token rotation does not invalidate PIN login; no tenant binding |

No product entry point produces a member-scoped PIN link: only
`/t/{id}/share?share_token=…` exists (`frontend/components/settings/group/QrCard.tsx:37`,
`frontend/app/(app)/t/[tenantId]/dashboard/page.tsx:139`,
`frontend/app/(app)/t/[tenantId]/members/page.tsx:286`). The PIN page already
accepts `?member_id=` (`frontend/app/(public)/t/[tenantId]/share/pin/page.tsx:48`),
so the missing piece is the admin-side copy action.

## Existing coverage (not duplicated)

- `backend/tests/test_ghost_login.py`, `test_ghost_schema.py`,
  `test_admin_pin_reset.py`, `test_register_ghost_merge.py` — 29 tests, green
  (in-process ASGI + SQLite). Unit/API level, not a live stack.
- `frontend/app/(public)/t/[tenantId]/share/pin/__tests__/share-pin.test.tsx` —
  bun + Testing Library, `ghostLogin` mocked.
- No e2e/browser infra existed anywhere before this plan.

## Phases

| Phase | File | Scope |
|-------|------|-------|
| 01 | `phase-01-harness-and-seed.md` | e2e harness: base URL config, seed fixtures, pytest marker, docker compose run instructions |
| 02 | `phase-02-backend-e2e-suite.md` | four journeys as live-stack HTTP tests |
| 03 | `phase-03-backend-fixes.md` | break #2, #3, #4 — ghost session endpoints + `share_token` validation |
| 04 | `phase-04-frontend-fixes.md` | break #1 + per-member PIN link + ghost session bootstrap |
| 05 | `phase-05-frontend-unit-tests-and-run.md` | middleware + auth bootstrap tests; full run; report |
| 06 | `phase-06-proxy-trust-and-fail-closed.md` | real client IP behind the proxy, fail-closed rate limiter, durable lockout + audit trail |

## Non-goals

- No Playwright / browser automation (decision: backend API e2e only).
- No new product features beyond the four fixes.
- No CI pipeline changes.
- No rewrite of the ghost auth service.

## Acceptance criteria

| Criterion | Evidence |
|-----------|----------|
| Ghost PIN login → member-scoped session works over HTTP | e2e journey 1 green against `http://localhost:8000` |
| Wrong PIN → 401; 5 wrong → 429; lockout → 423; archived → 403; no PIN → 400 | e2e journey 2 green |
| Register with `share_token` creates user + membership | e2e journey 3 green |
| Admin reset PIN invalidates outstanding token; new PIN works | e2e journey 4 green |
| Anonymous visitor reaches `/share/pin` | middleware unit test + manual dev-stack check |
| Ghost session does not bounce to `/login` | `/api/auth/me` + `/api/tenants` accept ghost JWT (e2e) |
| `share_token` validated against member's tenant | e2e: wrong-tenant token → 401/403 |
| Existing suites still green | `backend` pytest suite, `frontend` bun test |

## Additional defects found while the suite ran

| # | Defect | Fix |
|---|--------|-----|
| 5 | `POST /api/auth/ghost-login` accepted any `share_token` | the token must equal the member's tenant token; checked after the PIN so a wrong PIN still reports `invalid_pin` |
| 6 | The route built a fresh in-memory cache per request, so the rate-limit window and the lockout counter never carried over — the limits were dead in production | the route hands the service the shared `RedisCacheService` |
| 7 | The limiter keyed on the proxy's address, so every visitor of a tenant counted as one client and the 24-hour lockout was unreachable | `backend/app/shared/client_ip.py` reads the real client from `X-Forwarded-For`, trusted only for peers inside `TRUSTED_PROXY_CIDRS` |
| 8 | `RedisCacheService` swallowed every error, so a Redis outage turned the limiter into a no-op | strict mode raises `CacheUnavailableError`; the route answers 503 |
| 9 | The session rolled back on the error response, so the lockout flag and the audit row of a failed attempt were lost | the route commits the service's state before raising the HTTP error |

## Risks

- Dev stack images exist locally; `docker compose -f docker-compose.dev.yml up -d db redis backend`
  is expected to be fast. Frontend image rebuild is only needed for a manual
  browser check of break #1.
- Register journey needs an email verification code; dev compose ships real
  SMTP. Same workaround as the 2026-10-09 run: drive the join service
  directly and assert the DB-visible effect, or read the code from the DB.
- Ghost rate-limit counters live in Redis when `REDIS_HOST` is set; the
  rate-limit journey needs a clean key per run (unique member per test).

## Rollback

Each phase is additive or a small localized change; `git checkout` of the
touched files reverts. No migration is added (columns already exist from
`alembic/037_ghost_restore.py`).
