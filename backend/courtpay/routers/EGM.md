# courtpay/routers

## Overview

The routers that have no domain service yet: the auth surface and the
concerns it mounts — registration, password, profile, OAuth. They are
grouped by concern rather than by resource, and the shared dependencies and
token helper live in `auth_dependencies.py` so the concern modules can
import them without importing each other.

## Interface

### `auth.py` — router prefix `/api/auth`, tag `auth`

- `POST /api/auth/login` → `AuthResponse` — password login.
- `POST /api/auth/refresh` → `AuthResponse` — exchange a refresh token.
- `GET /api/auth/me` → `UserResponse` — the caller's identity. A ghost (PIN-only) member has no `users` row, so the session is described by the member row instead.
- `POST /api/auth/ghost-login` → `AuthResponse` — PIN-based auth for any active tenant member. Works for ghost rows (`user_id IS NULL`) and for linked real-user rows; the JWT carries `sub=user_id` for the latter so the main-app dependencies keep resolving.
- `_GHOST_LOGIN_STATUS_MAP` — maps a ghost-login failure discriminator to its HTTP status (`invalid_pin` → 401, `invalid_share_token` → 403, `archived` → 403, and friends).

### `registration.py` — mounted under the auth prefix

- `POST /api/auth/register/send-code` → `EmailDispatchResponse` (202) — generate a 6-digit verification code, store the hash plus a 15-minute TTL on the (new or refreshed) user row, and dispatch the email through ARQ. Answers 202 *only* when the mail job reached the broker; an address whose account is already verified is `409 email_taken`, and a broker failure is `503 email_dispatch_failed`.
- `POST /api/auth/register/verify-code` → `AuthResponse` — atomic code claim plus the optional share-token attach.
- `POST /api/auth/register/resend-code` → `EmailDispatchResponse` (202) — refresh the code and its TTL using the resend bucket. Same 409/503 mapping as `send-code`, plus `409 code_not_requested` when no `send-code` ever ran for the address.
- `_register_code_error_detail`, `_share_token_http_error`, `_claim_register_code`, `_register_profile_updates`, `_sync_register_profile_fields`, `_apply_register_profile` — helpers that map service errors to HTTP errors and apply the verified profile to the user row.

### `password.py`

- `POST /api/auth/forgot-password` → `MessageResponse` (202).
- `POST /api/auth/reset-password` → `MessageResponse`.
- `POST /api/auth/me/change-password` → `MessageResponse`.

### `profile.py`

- `GET /api/auth/me/bank-account` → `UserBankAccountResponse`.
- `PATCH /api/auth/me/bank-account` → `UserBankAccountResponse`.
- `GET /api/auth/me/webhook-secret` → `UserWebhookSecretResponse`.
- `POST /api/auth/me/webhook-secret/regenerate` → `UserWebhookSecretResponse`.
- `GET /api/auth/me/notification-preferences` → `NotificationPreferencesResponse` — the caller's optional channels plus whether Telegram/email are reachable.
- `PATCH /api/auth/me/notification-preferences` → `NotificationPreferencesResponse` — toggles `telegram`/`email`; in-app is not editable.

### `oauth.py`

- `GET /api/auth/google/login` — mint a CSRF state, persist the share context, redirect to Google.
- `GET /api/auth/google/callback` — validate the state, mint the JWT pair, redirect to the frontend `/oauth-callback` page.
- `_set_oauth_state_cookie`, `_read_oauth_state_cookie`, `_build_oauth_callback_redirect`, `_urlencode`, `_assert_oauth_state_matches`, `_validate_oauth_callback_state`, `_exchange_oauth_code`.

### `auth_dependencies.py`

- `get_auth_repository` — the repository dependency used by the auth routes.
- `get_auth_service` — the auth service dependency.
- `get_current_user` — the bearer-token dependency re-used by the auth routes.
- `_issue_token_pair` — mint a fresh access + refresh pair for a user row.
- `_complete_oauth_with_session`, `_finish_oauth_sign_in` — complete an OAuth sign-in and map join errors to HTTP errors.

## Invariants

- **`email_sent` describes the mail job, not the request.** A 202 with
  `email_sent: true` means a job is queued; `email_sent: false` is never
  returned, because the route would rather fail. The error discriminators
  (`code_invalid`, `code_expired`, `rate_limited`, `email_taken`,
  `code_not_requested`, `email_dispatch_failed`) are stable strings a
  frontend branches on without parsing free text.
- **A verified account is reported, not silently swallowed.**
  `send-code` / `resend-code` answer `409 email_taken` for an address whose
  account is already verified. `verify-code` already exposed that fact, so
  hiding it earlier only stranded the user on a code screen that could
  never be satisfied. An unknown address and an unverified account stay
  indistinguishable (both send a code).
- **The verification code is claimed atomically.** `verify-code` performs a
  single conditional UPDATE that matches on (email, hash, not-yet-expired,
  not-yet-verified), so two concurrent claims cannot both succeed.
- **The OAuth CSRF state is mandatory.** The callback validates the `state`
  query against the state cookie before any token is minted; a mismatch
  aborts the flow.
- **The OAuth state cookie is Lax and URL-safe base64 JSON**, carrying the
  share context so the sign-in can join the right tenant.
- **A ghost session is described by the member row.** `/api/auth/me` returns
  `is_ghost=true` with `member_id` / `tenant_id` for a PIN-only member.
- **A ghost PIN is a credential, not a password.** `ghost-login` therefore
  applies its own rate limiting and lockout (see
  `../services/auth/EGM.md`), not the generic login path.
- Routers stay thin: business rules live in `../services/EGM.md`.

## Side Effects

- Database reads and writes through the auth service and repository — user
  rows, verification-code columns, `password_reset_tokens`, bank-account
  fields and `webhook_secret`.
- Enqueues the verification email on ARQ (the SMTP send happens in the
  worker, so a transient mail outage never rolls back the user-row write).
- Issues and rotates cookies (the OAuth state cookie).
- Redirects to Google and to the frontend `/oauth-callback` page.
- Writes the plaintext verification code to the application log
  (`logger.info`) when `EMAIL_LOG_CODES` is enabled — dev/test only,
  never in production.

## Verification

- Run: `cd backend && uv run pytest`
