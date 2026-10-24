# Security Audit Report

**Project:** CourtPay (badminton_management)
**Scope:** normal user auth, ghost member auth, frontend auth/share/public routes, share-token + invite-pin flows
**Mode:** Comprehensive (read-only). No `--red-team`, no `--fix`.
**Date:** 2026-09-30
**Files inspected:** `backend/app/{config.py, auth/jwt.py, auth/password.py, routers/{auth,ghost,ghost_events,ical,tenants,members,join}.py, services/auth/service.py, shared/dependencies.py, middleware/ghost_rate_limit.py, models/{tenant,tenant_member}.py, main.py}`; `frontend/{middleware.ts, lib/{auth.tsx,api.ts,share-token.ts}, app/(public)/**/*.tsx, app/(auth)/**/*.tsx}`; root `.gitignore`.

**Stack detected:** Python 3.13 / FastAPI / SQLAlchemy async / bcrypt / PyJWT (HS256). React 19 / Next.js 16 / Bun.

**Tooling notes:** `pip-audit` not installed in environment; backend dependency CVE scan skipped. Frontend has no `npm audit --json` run (out of scope, auth surface is backend-driven).

---

## Summary

| Category        | Critical | High | Medium | Low | Info |
|-----------------|----------|------|--------|-----|------|
| Secrets         | 0        | 0    | 0      | 0   | 1    |
| Deps            | —       | —    | —      | —   | 1    |
| Code            | 3        | 3    | 1      | 2   | 3    |
| STRIDE/OWASP    | 1        | 1    | 1      | 1   | 1    |
| **Total**       | **4**    | **4**| **2**  | **3**| **6**|

Severity scale: Critical = exploitable now, data breach; High = exploit with moderate effort; Medium = limited exploitability; Low = defense-in-depth; Info = best practice.

---

## Findings

### Critical

| # | Severity | Category | File:Line | Description | Fix Recommendation |
|---|----------|----------|-----------|-------------|--------------------|
| 1 | Critical | A02 Crypto / A07 Auth | `backend/app/routers/ghost.py:84`, `:128`, `:182`; `backend/app/models/tenant_member.py:26` | **Ghost PIN stored plaintext.** `tenant_member.pin` is a `String` column. `verify_ghost_pin` compares `member.pin != data.pin`, `set_initial_pin` writes the raw value, `change_pin` writes `data.new_pin` directly. DB read = full PIN recovery for every member. | Hash ghost PIN with bcrypt (same as `app/auth/password.py`). Migrate existing rows with a one-shot `bcrypt.hashpw` pass + `password_version` column. Force PIN reset for all members on next login until migrated. |
| 2 | Critical | A02 Crypto | `backend/app/models/tenant.py:13`; `backend/app/services/tenants/service.py` (`set_pin`, `join`) | **Tenant invite PIN stored plaintext.** Same shape as finding 1 — `invite_pin` is a `String` column compared without hashing. DB compromise exposes every tenant's join PIN. | Hash invite PIN with bcrypt on `set_pin`/`create`; verify via `bcrypt.checkpw` in the `join` flow. |
| 3 | Critical | A07 Auth / DoS | `backend/app/routers/ghost.py` (entire file); `backend/app/middleware/ghost_rate_limit.py` | **Rate-limiter module exists but is not wired into ghost routes.** `check_verify`, `check_set_pin`, `check_change_pin` are defined but never imported by `ghost.py`. `/api/ghost/verify`, `/set-pin`, `/change-pin` are unbounded. With plaintext PINs (finding 1) and no min-length rule (finding 4), a 4-digit PIN is brute-forceable in seconds. | Wire the existing limiter into ghost.py (mirror `routers/join.py:54,76,110` pattern). Reject early with 429 before the DB hit. |
| 4 | Critical | A07 Auth | `backend/app/shared/dependencies.py:128-153` | **`get_tenant_member_from_token` accepts any valid JWT (admin or ghost) for ghost-event endpoints.** This was intentional so admins can preview share links, but combined with finding 3 (no PIN rate-limit), an attacker who learns a tenant's `share_token` UUID can iterate votes without ever minting a ghost session — `/api/ghost/events/{id}/vote` is gated by JWT, not PIN. | Add a per-member + per-IP rate-limit on `vote`/`unvote` (mirror `change_pin`). Consider a separate dep `get_tenant_member_from_pin` for write endpoints so reads stay admin-previewable but writes require a real ghost session. |

### High

| # | Severity | Category | File:Line | Description | Fix Recommendation |
|---|----------|----------|-----------|-------------|--------------------|
| 5 | High | A07 Auth | `backend/app/routers/ghost.py:99-102`; `backend/app/schemas/ghost.py` (or inline in ghost.py) | **No PIN length/complexity validation.** `GhostSetPinRequest.pin: str` accepts `""`, `"1"`, `"12345"`. Same for `GhostChangePinRequest.new_pin`. Combined with finding 1+3, a 1-char PIN is brute-forced in <10 attempts. | Add `pydantic.constr(min_length=4, max_length=8, pattern=r"^\d+$")` (or whatever the product wants) on the request models. Reject empty string explicitly. |
| 6 | High | A02 Crypto | `backend/app/config.py:6-7` | **JWT secrets fall back to weak defaults.** `JWT_SECRET = "dev-secret"`, `REFRESH_JWT_SECRET = "refresh-dev-secret"`. If production deploys without overriding env, JWTs are forgeable by anyone with the source code. | Remove the defaults; require env to be set. Add a startup check in `app/main.py` lifespan that aborts if either is empty or matches the dev literal. Rotate any token signed with the dev secret. |
| 7 | High | A07 Auth | `backend/app/config.py:9-10`; `backend/app/services/auth/service.py:81-129` | **24-hour access token, 7-day refresh, single-secret symmetric HS256.** A stolen `accessToken` is good for a full day. Refresh-token rotation is not implemented (`refresh` returns the same shape but no jti revocation list). | Drop access to ~15 min, implement refresh-token rotation with a server-side `jti` denylist (Redis already available — `settings.REDIS_HOST` is configured but unused in auth). Optionally migrate to RS256 with a key file so the signing key leaves env. |
| 8 | High | A07 Auth | `frontend/lib/context/auth.tsx:33-185`; `frontend/lib/api.ts:162-191`; `frontend/middleware.ts` | **No edge-layer auth gating.** `middleware.ts` only handles legacy redirects. Any anonymous user can fully load `/t/[tenantId]/calendar` and any other `(app)` page; data fetching then 401s in the browser. UX-only impact today (data is server-gated), but means the route tree is publicly enumerable and unauthenticated SSR-rendered markup leaks navigation chrome and copy. | Add a `middleware.ts` matcher for `/t/:path*` and `/profile` that 302s to `/login` when `token` cookie is absent. Keep `(public)` and `(auth)` groups unaffected. |

### Medium

| # | Severity | Category | File:Line | Description | Fix Recommendation |
|---|----------|----------|-----------|-------------|--------------------|
| 10 | Medium | A01 Broken Access Control | `backend/app/routers/tenants.py:55` | **`invite_code` returned in tenant list responses.** Combined with plaintext `invite_pin` (finding 2), anyone who can list tenants (any authenticated user) gets the `invite_code` of every tenant they can see. The PIN is the only thing protecting tenant boundary. | Drop `invite_code` from list payloads; keep it on `/tenants/{id}` for current members only, or rotate codes when listing is broad. |
| 11 | Medium | A05 Misconfig | `backend/app/main.py:46-52` | **CORS default is `http://localhost:3000` only.** Production must override `CORS_ORIGINS` env. If forgotten, the SPA can't talk to the API (fail-closed, not fail-open) — but it's a footgun: prod could ship with localhost CORS and silent 403s. | Add a startup check that fails if `CORS_ORIGINS` contains `localhost` in non-dev environments (introduce a `settings.ENV` field). |

### Low

| # | Severity | Category | File:Line | Description | Fix Recommendation |
|---|----------|----------|-----------|-------------|--------------------|
| 12 | Low | A04 Insecure Design | `frontend/lib/helpers/share-token.ts:1-53` | **`share_token` stored in localStorage, scoped per tenant.** Any XSS on the `(public)` surface exfiltrates the token. Mitigation lives at the framework boundary (React auto-escapes, no `dangerouslySetInnerHTML` found in `(public)/**` or `(auth)/**`) but defense-in-depth: CSP header is not configured. | Add `Content-Security-Policy` (Next.js `headers()` in `next.config.ts` or `middleware.ts`) restricting scripts to `'self'`. Move share_token to `httpOnly` cookie scoped to `/api/ghost/**` + `/api/ical/**` so JS can't read it. |
| 13 | Low | A09 Logging | `backend/app/routers/ghost.py:195` | `pin.changed` audit row stores `member_id` only, not source IP or user-agent. Limits forensic value. | Add `request.client.host` and `request.headers.get("user-agent")` to `payload`. |

### Info

| # | Severity | Category | File:Line | Description | Fix Recommendation |
|---|----------|----------|-----------|-------------|--------------------|
| 14 | Info | Secrets | `.gitignore`, `.env.example`, repo-wide grep | `.env` is gitignored; tracked files contain only placeholder names (`your-secret-key-here`, `your-telegram-bot-token`). No real credentials committed. | None. |
| 15 | Info | Deps | — | `pip-audit` not installed in this environment; backend dependency CVE status not assessed. Run separately: `uv tool run pip-audit -r backend/uv.lock`. | Run a periodic audit as part of release checks. |
| 16 | Info | XSS | `frontend/app/(public)/**/*.tsx`, `frontend/app/(auth)/**/*.tsx` | No `dangerouslySetInnerHTML`, `innerHTML`, `eval`, or `new Function` found in `(public)` or `(auth)` route trees. React auto-escapes JSX expressions. | None for these surfaces; keep enforcing. |
| 17 | Info | A07 Auth | `frontend/lib/context/auth.tsx:99-167` | `handleAuth`, `saveSession` correctly clear tokens on 401 and surface the failure. Refresh interceptor in `api.ts:233-261` retries once on 401 with the refresh token before giving up. Good UX. | None. |
| 18 | Info | STRIDE/Repudiation | `backend/app/services/auth/service.py:192-256` | Password reset uses a single-active-token constraint, hashed token storage (`sha256`), 30-min expiry, and increments `password_version` on use, which invalidates outstanding access/refresh tokens. Solid design. | None. |
| 19 | Info | A07 Auth | `backend/app/middleware/ghost_rate_limit.py:66-137` | Module exposes the exact API join.py needs (`check_join_phone_match`, etc.). Wiring is correct in `routers/join.py` but missing in `routers/ghost.py`. See finding 3. | Mirror the join.py wiring in ghost.py. |

---

## Disproven / Non-issues

- **CSRF on auth endpoints.** Bearer-token auth via `Authorization` header (set in `frontend/lib/api.ts:212-216`) is not automatically attached by the browser, so classic CSRF does not apply. State-changing endpoints on `(app)` are not cookie-authenticated.
- **SQL injection.** No string-concatenated SQL in any reviewed router; all queries use SQLAlchemy parameterized expressions.
- **iCal injection.** `routers/ical.py` builds the RFC-5545 body via a helper (`build_feed`) — events come from the DB and go through `str()`; standard escaping expected. (Did not open `build_feed` source; flagged here for a second look.)
- **XSS in `(public)` routes.** None of the reviewed pages render user-controlled HTML directly. `qrcode` library generates canvas/SVG; no `dangerouslySetInnerHTML` sinks.

---

## Top Three to Fix First

1. **Hash PINs (findings 1, 2).** One-shot migration script + bcrypt in ghost.py and tenant service. Until this lands, the DB is the PIN.
2. **Wire the existing rate limiter into ghost.py (finding 3).** Trivial change — copy the join.py pattern. Eliminates online brute-force.
3. **Refuse to start with default JWT secrets (finding 6).** One-line startup check in `app/main.py` lifespan; rotate any tokens signed with the dev literal.

---

## Unresolved Questions

- The body of `build_feed` in `routers/ical.py` was not opened during this audit. RFC-5545 escaping for event titles/descriptions should be verified before declaring the iCal surface clean.
- `mcp/.env` exists at the repo root; contents not inspected (out of scope for this audit, but worth a follow-up to confirm it is also gitignored or contains only placeholders).
