---
plan: 261006-2315-google-oauth
slug: google-oauth
status: ready
phases: 6
owner: backend + frontend
branch: 261001-1543-share-onboarding
created: 2026-10-06
---

# Plan: Google OAuth sign-in

## Outcome

User clicks **Continue with Google** on `/login` or `/register`. Backend redirects to Google's OAuth2 consent screen. On callback, backend exchanges the auth code, calls `VerificationService.register_or_login_oauth`, mints a JWT pair, sets cookies + redirects to `/oauth-callback`. Frontend callback page stores tokens, hydrates the user, and routes to the tenant context (or `/t` for fresh sign-ups). Existing email/password users auto-link (provider_subject recorded, password still works). New users created with `password_hash=NULL`, `auth_provider='google'`, `email_verified_at=NOW()` (provider-asserted verification).

## Constraints

- Backend OAuth2 redirect flow — no Google Identity Services SDK on the frontend.
- Share-token onboarding preserved through Google roundtrip (share_token + tenant_id + pin propagate via query string on the `/login` redirect, then echoed in cookies/state on the way back).
- CSRF: random `state` parameter on the login redirect, stored in a SameSite=Lax cookie, validated on callback.
- JWT pair delivered via cookies (`token=<access>; refresh_token=<refresh>`; SameSite=Lax; Path=/) matching the existing `setTokens` posture. No HttpOnly — frontend reads them back to populate localStorage.
- i18n keys for both locales; button slot on both pages.
- New `httpx`-based Google token exchange; no new dep (httpx >= 0.28.1 already present).
- `GOOGLE_CLIENT_ID/SECRET/REDIRECT_URI` settings; `REDIRECT_URI` has a sane dev default.
- Alembic head is `036_user_email_verification` — schema already supports OAuth; no migration in this plan.

## Non-goals

- Microsoft / Apple / GitHub providers (YAGNI).
- Google Identity Services One-Tap.
- OAuth refresh-token rotation against Google (the app's own JWT pair is rotated as today).
- Account-unlinking UI.
- `email_verified_at` deferred re-check (provider-asserted at first login, then frozen).

## Acceptance criteria

- `GET /api/auth/google/login` returns 302 to `https://accounts.google.com/o/oauth2/v2/auth?...` with `client_id`, `redirect_uri`, `scope=openid+email+profile`, `state=<random>`, `response_type=code`.
- `state` is also stored in a `oauth_state` cookie (SameSite=Lax) carrying the original `share_token` + `tenant_id` + `pin` payload.
- `GET /api/auth/google/callback?code&state` validates the state cookie, exchanges `code` via `POST https://oauth2.googleapis.com/token`, parses `id_token` to extract `(subject, email, name)`, then calls `register_or_login_oauth`.
- On success the callback sets `token=<jwt>` + `refresh_token=<jwt>` cookies and 302-redirects to `${FRONTEND_URL}/oauth-callback?user_id=...&name=...&email=...&tenant_id=...&member_id=...`.
- Existing email + provider_subject match → `provider_subject` set on the user row, password still works, `email_verified_at` populated if not already.
- New user → row inserted with `password_hash=NULL`, `auth_provider='google'`, `provider_subject=<sub>`, `email_verified_at=NOW()`.
- State mismatch / missing → callback returns 400 `oauth_state_invalid`.
- Code exchange failure → callback returns 400 `oauth_exchange_failed`.
- Frontend `/oauth-callback` page reads cookies + query → `saveSession` → route to `/t/<tenant>/telegram-link` (share context) or `/t`.
- `/login` and `/register` pages each render a `<a href="/api/auth/google/login?...">` "Continue with Google" button below the email form.
- Tests:
  - `test_register_or_login_oauth_existing_subject_returns_user`
  - `test_register_or_login_oauth_existing_unverified_email_links_provider`
  - `test_register_or_login_oauth_existing_verified_email_auto_links`
  - `test_register_or_login_oauth_new_user_creates_password_null_row`
  - `test_register_or_login_oauth_share_token_joins_tenant`
  - `test_oauth_login_redirect_constructs_google_authorize_url`
  - `test_oauth_login_preserves_share_context_in_state_cookie`
  - `test_oauth_callback_validates_state`
  - `test_oauth_callback_exchanges_code_and_returns_302`
  - `test_oauth_callback_invalid_grant_returns_400`
  - Update `test_oauth_stub_raises_not_implemented` → either remove or rewrite to assert the real impl path.
- Backend lint + tests pass; frontend `bun run build` + lint pass.

## Trade-offs

- **httpx vs authlib**: `httpx` chosen (already in deps). Adds ~30 LOC of OAuth token exchange; avoids pulling a heavyweight dep for one HTTP call. Fails first if Google changes token-endpoint response shape — mitigated by mocking in tests.
- **Cookie transport vs body transport**: cookie chosen. Existing `setTokens` already mirrors to both, frontend `getRefreshToken` falls back to `localStorage` only today — small edit to also read the cookie, otherwise the refresh-on-401 path breaks for OAuth users. One-line change in `api.ts`.
- **Auto-link verified email vs reject**: auto-link (user decision). Trade-off: password row becomes dual-identity (password + Google subject both authenticate). Wins documented, no exposure delta — same row, more auth paths.

## Better approaches

none — recommended direction is the requested one. User settled backend-OAuth2-redirect, auto-link, both pages.

## Phase index

| Phase | File | Goal |
|---|---|---|
| 1 | phase-1-backend-deps-env.md | `Settings` + `.env.example` + OAuth deps wiring |
| 2 | phase-2-oauth-service-impl.md | Replace `register_or_login_oauth` stub with real impl |
| 3 | phase-3-oauth-router.md | `/api/auth/google/login` + `/api/auth/google/callback` |
| 4 | phase-4-frontend-ui.md | Cookie-refresh fallback + `/oauth-callback` page + login/register buttons + i18n |
| 5 | phase-5-tests.md | Backend unit tests + frontend build + ESLint pass |
| 6 | phase-6-verify-review.md | Run pre-commit hooks, code-reviewer pass, full backend test suite |

## File ownership

- Phase 1-3: backend only (`backend/app/config.py`, `backend/.env.example`, `backend/app/services/auth/{service,verification_service,errors}.py`, `backend/app/routers/auth.py`).
- Phase 4: frontend only (`frontend/app/(auth)/login/page.tsx`, `frontend/app/(auth)/register/page.tsx`, `frontend/app/oauth-callback/page.tsx` (new), `frontend/lib/api.ts`, `frontend/lib/context/auth.tsx`, `frontend/lib/i18n/locales/{en,vi}/auth.ts`).
- Phase 5: `backend/tests/test_oauth.py` (new), frontend `bun run build`.
- Phase 6: full repo + `pre-commit run --all-files`.

No cross-cutting phase edits → no merge conflicts at the file level.

## Risks

- Google OAuth requires real `CLIENT_ID/SECRET` in dev. Phase 5 tests mock the token endpoint via httpx transport mock; happy-path integration needs real creds (out of scope for this plan; documented in `.env.example`).
- `Google callback URL?redirect_uri_mismatch` → callback URL must match Google's console config; the `GOOGLE_REDIRECT_URI` default in `.env.example` points to `http://localhost:8000/api/auth/google/callback`.
- Existing tests that mock `_send_email` or assume email-format auth must keep passing. The OAuth path bypasses `send_code` entirely.

## Handoff

After all phases: `/ak:cook plans/261006-2315-google-oauth/plan.md --auto --tdd`.
