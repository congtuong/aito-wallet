# courtpay/services/auth

> Domain rules: `docs/domain/members-auth.md`. This file owns this package's
> symbols and local traps only.

## Overview

The authentication domain: registration by email code, password login,
refresh, Google OAuth, password recovery, the ghost (PIN-only) portal
login, admin PIN management, and the email senders that deliver the codes.
The verification service is assembled from two mixins (codes, OAuth) over a
single `VerificationService`; the errors live in their own module so the
auth and tenant services can both raise `PinRequiredError` without an
import cycle.

## Interface

### `service.py`

- `AuthService`
  - `register(...)`, `login(...)`, `refresh(...)`, `get_current_user(...)`
  - `update_bank_account(...)`, `get_webhook_secret(...)`, `regenerate_webhook_secret(...)`
  - `request_password_reset(...)`, `send_password_reset_email(...)`, `restore_password_reset_after_failed_delivery(...)`
  - `reset_password(...)`, `change_password(...)`
- `RegisterJoinResult` — outcome of an atomic register+join. `member_id` and `tenant_id` are populated only when the register ran with share context.
- `PasswordResetDispatch` — the payload for a queued password-reset email.

### `verification_service.py`

- `VerificationService(VerificationCodesMixin, VerificationOAuthMixin)` — the single-call API: `send_code`, `verify_code`, `resend_code`, `cleanup_unverified_users`, `register_or_login_oauth`.
- `CodeDispatchStatus` (`dispatch.py`) — what a code request did: `sent`, `already_registered`, `nothing_to_send`, `queue_unavailable`. `send_code`/`resend_code` return it; the router maps it to 202 / 409 / 503. `email_queued` is the only state that means a mail job exists.
- `find_user_by_email` (`email_lookup.py`) — the canonical email lookup (trimmed, lower-cased, case-insensitive query). Every auth path resolves a user through it, so `TuongBCK@Gmail.com` and `tuongbck@gmail.com` are one account.

### `verification_codes.py`

- `VerificationCodesMixin`
  - `send_code(...)` — generate the code, hash it, write it into the user row, enqueue the email. Returns `CodeDispatchStatus`: `already_registered` for a verified account (nothing written, nothing sent), `sent` when the broker took the job, `queue_unavailable` when it did not.
  - `verify_code(...)` — claim the verification code atomically.
  - `resend_code(...)` — refresh the code and its TTL for an unverified user without re-hashing the password. Returns `already_registered` for a verified user and `nothing_to_send` when no code was ever issued.
  - `_send_email(...) -> bool` — True only when the ARQ broker accepted the job; a broker failure is logged and reported, never raised (the in-DB code stays valid).
  - `cleanup_unverified_users(...)` — delete rows whose `email_verified_at` is NULL and whose row is older than the retention window. Returns the row count.
- `RegisterJoinResult` — the outcome of an atomic register+join.
- `VERIFICATION_CODE_TTL_MINUTES = 15` — the code's lifetime.
- `CODE_LOG_MARKER = "email-verification-code"` — the stdout marker used when `EMAIL_LOG_CODES` is on.
- `_hash_code` — the SHA-256 hex digest of the code.
- `_log_code` — write the code to stdout when explicitly enabled.
- `_now` — legacy alias delegating to the shared time helper.

### `verification_oauth.py`

- `VerificationOAuthMixin`
  - `register_or_login_oauth(...)` — OAuth register-or-login; three paths converge on a single `User` row.
- `_link_oauth_identity` — path 2: write the OAuth identity onto an existing email row, marking it verified and clearing the verification-code columns.
- `_register_oauth_user` — path 3: insert a brand-new user with `password_hash=NULL`; a unique-constraint trip on `(auth_provider, provider_subject)` is handled as a race.
- `_complete_oauth_login` — wrap the optional tenant-join so a bad PIN or share token does not leave the user-row write behind (a savepoint pattern).

### `errors.py`

- `PinRequiredError` — a join targeted a PIN-protected tenant without the PIN. HTTP 400, discriminator `pin_required`.
- `EmailNotVerifiedError` — raised by `AuthService.login` for an unverified (or password-less pending) account; the login route maps it to `403 email_not_verified`. The `requires_verified_email` dependency raises the same discriminator for authenticated write paths.
- `PasswordNotSetError` — raised by `AuthService.login` for a **confirmed** account with no password, i.e. one created by an OAuth sign-in; the route maps it to `403 password_not_set`. "Verify your email" would be wrong (it already is) and a dead end (there is no code to claim); the client points at the provider button or the forgot-password flow instead.
- `CodeInvalidError` — the supplied code does not match the stored hash. HTTP 401, discriminator `code_invalid`.
- `CodeExpiredError` — the stored code's TTL has elapsed. HTTP 401, discriminator `code_expired`.
- `CodeRateLimitedError` — declared but not raised: the 429 `rate_limited` is produced directly by the registration router, which checks the process-local bucket before the service is called.
- `EmailAlreadyRegisteredError` — the email already belongs to a verified user. HTTP 401, discriminator `email_taken`.

### `ghost_login.py`

- `GhostLoginService`
  - `login(...)` — PIN-based auth for a ghost member, with rate limiting, lockout, audit and JWT minting.
- `GhostLoginError` — discriminated error so the route layer picks the right status code.
- `_SlidingWindow` — a timestamp list with monotonic-window pruning, stored as a JSON list of epoch-seconds floats (portable across the Redis and in-memory caches).
- `RATE_LIMIT_ATTEMPTS = 5`, `RATE_LIMIT_WINDOW = 15 minutes` — the per-`(member, ip)` guess budget.
- `LOCKOUT_ATTEMPTS = 10`, `LOCKOUT_WINDOW = 24 hours` — the per-member lockout.
- `TENANT_RATE_LIMIT_ATTEMPTS = 20`, `TENANT_RATE_LIMIT_WINDOW = 15 minutes` — the tenant-wide guess budget for one client.
- `verify_member_auth_version(payload, db)` — re-read the member row from the session and raise `InvalidTokenError` when a token's `member_auth_version` claim is behind the live row; a no-op when the payload has no `member_id` claim.
- `_rl_key`, `_tenant_rl_key`, `_lock_key` — the cache keys.
- `_load_window_times`, `_window_state`, `_sliding_window_append`, `_sliding_window_reset` — the window operations. `_window_state` returns `(count, retry_after_seconds)`.

### `pin_code.py`

- `PinCodeService`
  - `send(user, ...)` — issue a code for the user, store it, and email it. Returns the plaintext code (the caller logs it in dev).
  - `verify(user, code)` — true when the code is the user's current, unexpired code. A wrong code, an expired code and a missing code are all the same answer.
  - `consume(user)` — clear the code; it authorised one change, not many.
- `CODE_TTL_MINUTES = 10` — the PIN-confirmation code's lifetime.

### `pin_reset.py`

- `PinResetService`
  - `reset(...)` — generate a new six-digit PIN, hash it with bcrypt, clear `pin_disabled_at`, bump `auth_version`, write an audit-log row. Returns the plaintext PIN for out-of-band delivery.
  - `set_pin(...)` — set a chosen PIN.
- `PinResetError` — discriminator base so the router can surface stable HTTP codes.
- `MemberNotFoundError` — the member does not exist.
- `InvalidPinError` — the PIN is not six digits.

### `email_sender.py`

- `EmailSender` — abstract base for all transactional email senders. `is_configured()`, `send(...)`, `build_message(...)`, `send_to(...)`.
- `PasswordResetEmailSender` — `build_message` for the password-reset email.
- `VerificationCodeEmailSender` — `build_message` for the verification-code email.

### `oauth_client.py`

- `GoogleOAuthClient` — stateless, created per request and injected with the app's settings.
  - `is_configured` — a read-only property, not a method: whether the Google client id/secret are set.
  - `authorize_url(...)` — build the consent-screen URL; raises when the config is missing.
  - `exchange_code(code)` — POST the code to Google's token endpoint and return the parsed claims.
- `OAuthNotConfiguredError` — the Google client id is missing; the router maps it to 503.
- `OAuthExchangeError` — the Google token endpoint failed; the router maps it to 400.
- `GOOGLE_AUTHORIZE_URL`, `GOOGLE_TOKEN_URL`, `GOOGLE_SCOPES = ("openid", "email", "profile")`.
- `_build_token_form`, `_post_token_request`, `_ensure_token_response_ok`, `_parse_token_payload`, `_extract_id_token`, `_ensure_required_claims`, `_decode_jwt_claims`.

### `cleanup.py` — ARQ cron entry points

- `send_verification_email_job(...)` — ARQ function that builds the verification message and sends it via SMTP. It lives outside the request handler so a transient SMTP outage does not delay the response or roll back the user-row write that issued the code.
- `run_cleanup_unverified_users(...)` — ARQ cron, daily 01:00 UTC. Hard-deletes unverified rows older than 24h.

## Invariants

- **Login refuses an unverified account with 403 `email_not_verified`.** A pending registration carries no password (the real hash is written when the code is claimed), so "Invalid email or password" would be both wrong and a dead end. A password-less account whose address **is** confirmed (an OAuth account) answers `403 password_not_set` instead — the two states are different problems with different next steps. A verified account with a wrong password stays a plain 401 — the password is checked before the verification flag, so a wrong guess never distinguishes account states.
- **A pending registration has no password column value.** `send_code` writes `password_hash = NULL`; claiming the code with an empty password is a `400 password_required` (an account with no password would be unloggable), and a resend never touches an existing hash.
- **The verification code is claimed atomically.** `verify_code` performs a
  single conditional UPDATE matching on (email, hash, not-yet-expired,
  not-yet-verified), so two concurrent claims cannot both succeed.
- **The send path is idempotent against verified users.** It is a silent
  no-op, so the endpoint never discloses whether an email is registered.
- **An already-verified email cannot be claimed.** `EmailAlreadyRegisteredError`
  is raised from the user row alone — before the submitted code is
  compared — so it discloses that the address belongs to a *verified*
  account. An unknown address and an unverified account are
  indistinguishable to the caller.
- **The code is stored as a SHA-256 hash**, never in plaintext; the
  plaintext exists only in the email and in the dev log.
- **The code TTL is 15 minutes** (registration) and **10 minutes** (PIN
  confirmation).
- **OAuth sign-in converges on one `User` row.** An existing identity
  match, an existing email row linked with the identity, and a brand-new
  registration all end at the same row.
- **Every OAuth login leaves the address verified.** The provider asserted
  it, so all three paths confirm `email_verified_at` (path 1 included, which
  repairs rows created before that rule existed) and clear any pending
  verification code so the cleanup job cannot delete a provider-verified
  account.
- **A failed tenant-join does not leave a user-row write behind.** The
  optional join runs inside a savepoint.
- **The ghost login is rate limited on three axes.** A per-`(member, ip)`
  window (5 per 15 min), a per-member lockout (10 per 24 h) and a
  tenant-wide guess budget for one client (20 per 15 min) — because the
  group shares one portal link, the per-member window alone would let a
  caller try five PINs on *every* member.
- **A wrong PIN, an expired code and a missing code are indistinguishable**
  to the caller.
- **The ghost PIN is hashed with bcrypt** and the plaintext is returned
  exactly once, to the admin who resets it.
- **A PIN reset bumps `member.auth_version`**, invalidating the member's
  outstanding sessions.
- **The OAuth client is stateless and per-request**, so a test can swap the
  transport by monkeypatching the instance methods rather than module-level
  `httpx`.
- **The Google ID token is decoded without verifying its signature** — the
  token arrived over TLS from Google, which is the trust anchor for that
  exchange.

## Side Effects

- Database reads and writes on `users`, `tenant_members`,
  `password_reset_tokens`, and the verification-code columns.
- Enqueues emails on ARQ (verification codes, password resets) — the SMTP
  send happens in the worker, so a mail outage never rolls back the row
  write the code depends on.
- Reads and writes the shared cache (Redis) for the rate-limit windows and
  the lockout counter.
- Outbound HTTPS to Google's OAuth endpoints (`httpx.AsyncClient`).
- Writes `activity_logs` rows for PIN changes and resets.
- The SMTP layer is wrapped in `asyncio.to_thread` because `smtplib` is
  blocking.
- `run_cleanup_unverified_users` hard-deletes unverified user rows.

## Verification

- Run: `cd backend && uv run pytest`
