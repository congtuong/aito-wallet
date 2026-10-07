# Phase 01 — Backend Foundation

**Priority:** P1
**Status:** Pending
**Description:** Migration adds `email_verified_at` + verification columns to `users`. New `EmailSender` ABC. New `VerificationService`. New errors. SMTP refactor folds old `email_service.py` into `email_sender.py`.

## Context Links

- Contract: [`./contract.md`](./contract.md)
- Existing email transport: [`backend/app/services/auth/email_service.py`](../../backend/app/services/auth/email_service.py)
- Existing User model: [`backend/app/models/user.py`](../../backend/app/models/user.py:1-26)
- Test fixture pattern: [`backend/tests/conftest.py:212`](../../backend/tests/conftest.py:212)

## Key Insights

- No existing `ABC` / `abstractmethod` usage in `backend/app/`. We introduce the first one. Pattern: `EmailSender(ABC)` with concrete `send()` and abstract `build_message()`. Subclasses stay small.
- Storing the verification code hash on `users` (vs a separate table) keeps the migration additive and the verify-step atomic via a single `UPDATE`. Trade-off: stale rows for unverified sign-ups (acceptable; cleanup is a separate concern).
- Code is 6 digits → `secrets.randbelow(1_000_000)` formatted to 6 chars with leading zeros.
- Hash: `hashlib.sha256(code.encode()).hexdigest()` — same scheme as the existing `_hash_reset_token()` in `service.py:441`. No pepper; rate-limit + ttl are the protections.
- `post_commit_tasks` pattern from `routers/auth.py:191-202` is the right place to enqueue the verification email.

## Requirements

### Functional — `EmailSender` ABC
- `is_configured()` returns `settings.EMAIL_ENABLED and settings.SMTP_HOST is not None`.
- `send(message)` opens SMTP, applies TLS / login per settings, sends. No-ops if not configured. Wraps blocking `smtplib` in `asyncio.to_thread`.
- `send_to(*, to_email, **ctx)` builds → sends in one call. Sets `From` header.
- `build_message(*, to_email, **ctx)` is abstract; subclasses return an `EmailMessage`.

### Functional — `PasswordResetEmailSender`
- Migrate the existing `SmtpPasswordResetEmailSender.send_password_reset_email` body into `build_message`. Method signature is unchanged from `auth/service.py` callers' perspective.

### Functional — `VerificationCodeEmailSender`
- Builds a plaintext email with the 6-digit code and TTL minutes.
- Subject: "Your CourtPay verification code".

### Functional — Password Hashing

- `hash_password(password)` from `app.auth.password` is the existing helper. Called inside `send_code` when writing the user row. Verification step does NOT touch the password.

### Functional — Verification Service
- `send_code(*, email, name, password)`:
  - Generate code (6 digits, leading zeros).
  - Upsert user row in one statement:
    ```sql
    INSERT INTO users (email, name, password_hash, email_verification_code_hash, email_verification_expires_at, email_verified_at)
    VALUES (?, ?, sha256-hash-of-password, sha256(code), NOW() + 15m, NULL)
    ON CONFLICT (email) DO UPDATE SET
      password_hash = EXCLUDED.password_hash,
      email_verification_code_hash = EXCLUDED.email_verification_code_hash,
      email_verification_expires_at = EXCLUDED.email_verification_expires_at
    WHERE users.email_verified_at IS NULL
    ```
    If conflict + verified user exists → silent no-op (don't leak); rate-limit still consumed.
  - Enqueue `send_verification_email` in `session.info["post_commit_tasks"]`.
  - Rate-limit: `check_send_code(email)` (`5 / 3600s`); `check_resend_code(email)` is a separate bucket called by `resend_code` only.
- `verify_code(*, email, code, share_token=None, tenant_id=None, pin=None) -> tuple[User, RegisterJoinResult]`:
  - `UPDATE users SET email_verified_at = NOW(), email_verification_code_hash = NULL, email_verification_expires_at = NULL WHERE email = ? AND email_verification_code_hash = sha256(?) AND email_verification_expires_at > NOW()`.
  - If `rowcount != 1`: read the row to discriminate `code_invalid` vs `code_expired` vs `email_taken`.
  - On success: atomic join if `share_token` + `tenant_id` are present (reuse `AuthService.register` join logic — pass already-existing user).
  - Returns `(User, RegisterJoinResult)`.
- `resend_code(*, email)`: regenerates code + ttl; preserves existing password_hash. Rate-limited via `check_resend_code` instead.

### Functional — OAuth stub (future plan consumes)

`AuthService.register_or_login_oauth(*, provider, subject, email, name, share_token=None, tenant_id=None, pin=None) -> tuple[User, RegisterJoinResult]`:
- Stub method signature in this PR. Implementation deferred to a future plan.
- Lookup by `(auth_provider, provider_subject)`; fallback to `email` match; set `email_verified_at = NOW()` if provider asserts.
- Pure signature + docstring + `NotImplementedError` raise. No business logic yet. ~5 LOC.
- Purpose: lock the public contract so OAuth plan doesn't refactor `AuthService`.
- `cleanup_unverified_users(*, retention_hours: int = 24) -> int`: deletes rows where `email_verified_at IS NULL AND created_at < NOW() - retention_hours`. Returns deleted count. Safe to run hourly — unverified users have no FK-referenced rows. Called by ARQ cron in phase 02.

### Functional — Errors
Append to `backend/app/services/auth/errors.py`:
- `EmailNotVerifiedError`
- `CodeInvalidError`
- `CodeExpiredError`
- `CodeRateLimitedError`
- `EmailAlreadyRegisteredError`

### Non-Functional

- Migration is reversible (downgrade drops the 3 columns).
- ABC + subclasses compile clean.
- Existing password-reset tests stay green.

## Related Code Files

### Create

- `backend/alembic/versions/036_user_email_verification.py` — add 3 columns; nullable; `down_revision = "035_drop_ghost_pathway"`.
- `backend/app/services/auth/email_sender.py` — `EmailSender` ABC + `PasswordResetEmailSender` + `VerificationCodeEmailSender`.
- `backend/app/services/auth/verification_service.py` — `VerificationService` class.
- `backend/tests/test_email_verification.py` — unit tests for ABC, code gen, hash, send + verify atomic claim.

### Modify

- `backend/app/models/user.py` — add 3 columns.
- `backend/app/services/auth/errors.py` — append 5 new exceptions.
- `backend/app/middleware/register_rate_limit.py` — add `check_send_code`, `check_resend_code` functions. Reuse `limiter` singleton.

### Delete

- `backend/app/services/auth/email_service.py` — folded into `email_sender.py`. Update all import sites.

## Implementation Steps

### TDD: Tests Before

1. Write `test_email_verification.py::test_email_sender_is_configured_returns_false_when_smtp_host_missing`.
2. Write `test_email_verification.py::test_email_sender_send_noops_when_not_configured`.
3. Write `test_email_verification.py::test_verification_service_generates_six_digit_code` (assert length + digits).
4. Write `test_email_verification.py::test_verification_service_send_code_stores_hash_and_ttl` (insert via service → read row → assert hash + ttl).
5. Write `test_email_verification.py::test_verification_service_send_code_is_silent_for_verified_user` (assert no row write when user exists with `email_verified_at IS NOT NULL`).
6. Write `test_email_verification.py::test_verification_service_verify_code_claims_atomically` (two parallel verify calls → exactly one wins).
7. Write `test_email_verification.py::test_verification_service_verify_code_raises_invalid_for_wrong_code`.
8. Write `test_email_verification.py::test_verification_service_verify_code_raises_expired_for_old_code` (tweak ttl).
9. Write `test_email_verification.py::test_send_code_rate_limit` (6th call in 1 hour returns rate-limited).
10. Write `test_email_verification.py::test_resend_code_separate_bucket` (1 resend per minute; send is unaffected).
11. Write `test_email_verification.py::test_cleanup_deletes_only_old_unverified_rows` (insert 3: fresh-unverified, old-unverified, old-verified → call cleanup with retention=24h → only old-unverified deleted).
12. Write `test_email_verification.py::test_cleanup_no_op_for_verified_user` (insert verified user with old created_at → not deleted).
13. Write `test_email_verification.py::test_send_code_for_oauth_provider_creates_no_password_row` (manually INSERT OAuth-style user row with `password_hash=NULL, auth_provider='google', provider_subject='gid-123'`); confirm registration doesn't break.
14. Write `test_email_verification.py::test_oauth_stub_raises_not_implemented` (call `register_or_login_oauth`; expect `NotImplementedError`).

Run all — expect RED.

### Implementation

11. Migration `036_user_email_verification.py`:
    - `op.alter_column("users", "password_hash", existing_nullable=False, nullable=True)` — OAuth users have no password.
    - `op.add_column("users", sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True))` — nullable; backfill all existing users to NULL (re-verify on next login).
    - `op.add_column("users", sa.Column("email_verification_code_hash", sa.String(64), nullable=True))`.
    - `op.add_column("users", sa.Column("email_verification_expires_at", sa.DateTime(timezone=True), nullable=True))`.
    - `op.add_column("users", sa.Column("auth_provider", sa.String(20), nullable=False, server_default="password"))` — OAuth prep.
    - `op.add_column("users", sa.Column("provider_subject", sa.String(255), nullable=True))` — OAuth prep.
    - `op.create_index("ix_users_email_verified_at", "users", ["email_verified_at"])` — cleanup-cron query uses partial scan.
    - `op.create_unique_constraint("uq_users_auth_provider_subject", "users", ["auth_provider", "provider_subject"])` — OAuth linkage.
    - Downgrade: drop unique constraint + indexes + 5 columns + restore password_hash NOT NULL (will fail if any NULL rows exist; document).
12. Update `User` model — 5 mapped columns (`email_verified_at`, `email_verification_code_hash`, `email_verification_expires_at`, `auth_provider`, `provider_subject`) + make `password_hash` nullable.
13. New `email_sender.py` with ABC + 2 subclasses.
14. Delete `email_service.py`. Update imports in `auth/service.py` (one import line at top).
15. New `verification_service.py`. Implement `send_code`, `verify_code_and_create_user`, `resend_code`, `cleanup_unverified_users`. Use `secrets.randbelow(1_000_000)` for code; `f"{code:06d}"` for zero-padded. `cleanup_unverified_users` does `DELETE FROM users WHERE email_verified_at IS NULL AND created_at < NOW() - retention_hours` and returns rowcount.
16. Add 5 errors to `errors.py`.
17. Add `check_send_code` + `check_resend_code` to `register_rate_limit.py`. Constants: `SEND_LIMIT=5`, `SEND_WINDOW=3600`, `RESEND_LIMIT=1`, `RESEND_WINDOW=60`.

### TDD: Tests After

18. Run all new tests → expect GREEN.
19. Run existing `test_register_join_atomic.py` — expect broken (it calls legacy `/register`); do NOT fix here, that's phase 2.

### Refactor

20. Lift the SMTP `_send_blocking` body into `EmailSender.send` — confirmed DRY.
21. Verify `AuthService.__init__` no longer instantiates `SmtpPasswordResetEmailSender` (it now uses the new `PasswordResetEmailSender` from `email_sender.py`).

## Success Criteria

- `pytest backend/tests/test_email_verification.py -x` → all green.
- `alembic upgrade head --sql` shows only 3 new nullable columns.
- `alembic downgrade base --sql` drops them.
- `python -c "from app.services.auth.email_sender import VerificationCodeEmailSender; print(VerificationCodeEmailSender.__mro__)"` shows ABC inheritance.
- `python -c "from app.services.auth.email_service"` raises `ModuleNotFoundError` (file deleted).

## Risk Assessment

| Risk | Mitigation |
|---|---|
| Pending-user row collision with verified user | `send_code` checks `email_verified_at IS NOT NULL` and silently no-ops; never overwrites verified rows. |
| Atomic claim race in SQLite (test env) | `UPDATE ... WHERE` with `rowcount` check works in SQLite; no `SELECT FOR UPDATE` needed. |
| Code-hash collision (1M codes × sha256) | Negligible. Treat as `code_invalid` to surface. |
| Migration breaks if 035 not yet applied | `down_revision = "035_drop_ghost_pathway"` enforces ordering. |
| Test rate-limiter leaks | Extend `_reset_register_rate_limiter` fixture in phase 2 (conftest fixture scopes are shared). For phase 1, the new buckets use the same `limiter` so the existing fixture resets them too. |

## Security Considerations

- Code is one-time-use: `UPDATE ... SET used_at = NOW()` pattern via the hash-NULL-on-success claim. Successful verify sets `email_verification_code_hash = NULL` so a stolen token post-success yields 0 matches → `code_invalid`.
- Code ttl 15 min means replay window is short.
- Rate-limit on send and resend separately: resend alone doesn't bypass the 5/hr cap.
- Hash with sha256; no plaintext column. Mirrors existing `_hash_reset_token`.
- Service no-ops SMTP when not configured: prevents accidental credential exposure in dev. No mail is sent, but the code row is still written so the verify step works in test/CI.

## Next Steps

Phase 02: wire the verification service into FastAPI routes, remove legacy `/register`, add `requires_verified_email` guard dependency, apply guards to tenant-create / tenant-join / event-post services.