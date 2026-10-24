---
title: "Email Verification (6-digit code) for Register Flow"
description: "Two-step sign-up: backend sends 6-digit code via SMTP, user enters it, account is created and JWT issued. Replaces legacy direct register."
status: pending
priority: P1
effort: 16h
branch: feat/email-verification-register
tags: [feature, backend, frontend, auth]
---

# Email Verification (6-digit code) for Register Flow

## Outcome

A new sign-up completes only after the user enters a 6-digit code sent to their email.
Unverified users can log in but cannot create tenants, join tenants, or post events.
A persistent banner prompts verification. All existing users re-verify on next login.

## Locked Decisions

| Decision | Choice |
|---|---|
| Flow shape | Replace legacy `/register` (no feature flag) |
| Code TTL | 15 minutes |
| Send rate limit | 1 / min / email + 5 / hr / email |
| Resend bucket | Separate from send bucket; 1 / min / email |
| Enforcement | Login allowed, banner shown, writes (tenant-create, tenant-join, event-post) blocked until verified |
| Migration | All existing users `email_verified_at = NULL`, re-verify on next login |
| Unverified-row GC | ARQ cron `cleanup_unverified_users` daily at 01:00 UTC, retention 24h, hard delete `WHERE email_verified_at IS NULL AND created_at < NOW() - 24h` |
| OAuth-ready schema | `password_hash` nullable + `auth_provider` (default `'password'`) + `provider_subject` + unique `(auth_provider, provider_subject)` constraint. `register_or_login_oauth` stub added to `AuthService`. Implementation deferred to future plan. |
| Email transport | Refactor `email_service.py`: `EmailSender` ABC + `PasswordResetEmailSender` and `VerificationCodeEmailSender` subclasses |
| Backend test framework | pytest + pytest-asyncio (no change) |
| Frontend test framework | bun:test + @testing-library/react (no change) |

## Cross-Plan Dependencies

None.

## Files Touched

### Create

- `backend/alembic/versions/036_user_email_verification.py`
- `backend/app/services/auth/email_sender.py` — new `EmailSender` ABC + subclasses
- `backend/app/services/auth/verification_service.py` — code gen / hash / verify / rate-limit / cleanup
- `backend/app/services/auth/cleanup.py` — ARQ cron wrapper for `cleanup_unverified_users`
- `backend/app/services/auth/errors.py` — `EmailNotVerifiedError`, `CodeInvalidError`, `CodeExpiredError`, `CodeRateLimitedError`, `EmailAlreadyRegisteredError`
- `backend/tests/test_email_verification.py`
- `backend/tests/test_cleanup_cron.py`
- `frontend/app/(app)/components/EmailVerificationBanner.tsx`

### Modify

- `backend/app/models/user.py` — 3 cols: `email_verified_at`, `email_verification_code_hash`, `email_verification_expires_at`
- `backend/app/services/auth/email_service.py` — delete; fold SMTP into `email_sender.py`
- `backend/app/services/auth/service.py` — `AuthService.register` split into `send_code` + `verify_code_and_create_user`
- `backend/app/tasks/worker.py` — register `cleanup_unverified_users` cron (hourly)
- `backend/app/routers/auth.py` — add 3 routes, remove legacy `/register`, add `requires_verified_email` guard dep
- `backend/app/schemas/auth.py` — `SendCodeRequest`, `VerifyCodeRequest`, `EmailVerifiedRateLimitError`
- `backend/app/middleware/register_rate_limit.py` — add `check_send_code` + `check_resend_code` buckets; reuse `limiter` directly
- `backend/app/services/tenants/service.py` — guard create / join with email_verified
- `backend/app/services/events/...` — guard event-post / vote with email_verified (find owning service)
- `backend/tests/test_register_join_atomic.py` — replace legacy tests with atomic code flow
- `frontend/app/(auth)/register/page.tsx` — rewrite as 2-step wizard with `OTPField`
- `frontend/app/(auth)/register/__tests__/register-direct.test.tsx` — rename → `register-otp.test.tsx`, rewrite
- `frontend/app/(app)/layout.tsx` — mount `<EmailVerificationBanner />` after auth check
- `frontend/lib/api.ts` — add `authApi.sendCode()`, `authApi.verifyCode()`, `authApi.resendCode()`; keep deprecated `register()` shim or remove
- `frontend/lib/context/auth.tsx` — `register` no longer exists; add `useAuth().signUp()`, `useAuth().confirmCode()`
- `frontend/lib/i18n/locales/{en,vi}/auth.ts` — add `auth.verify.*` keys
- `frontend/lib/types.ts` — add `SendCodeRequest`, `VerifyCodeRequest`, `EmailVerifiedFlag` on `UserResponse`

## Phases

| # | Phase | Status | File |
|---|---|---|---|
| 1 | Backend foundation (migration + EmailSender ABC + VerificationService + errors) | pending | [phase-01](./phase-01-backend-foundation.md) |
| 2 | Backend routes + write-guards + legacy `/register` removal | pending | [phase-02](./phase-02-backend-routes-and-guards.md) |
| 3 | Frontend wizard (2-step register, `OTPField`) | pending | [phase-03](./phase-03-frontend-wizard.md) |
| 4 | Frontend banner + write-path guards + i18n | pending | [phase-04](./phase-04-frontend-banner-and-blocking.md) |
| 5 | Red-team + validation + full test pass | pending | [phase-05](./phase-05-review-gates.md) |

## Dependencies

- Backend: `app.config.settings.EMAIL_*` / `SMTP_*` already present (`backend/app/config.py:22-28`)
- Frontend: `@base-ui/react/otp-field` shipped (`frontend/node_modules/@base-ui/react/otp-field/`)
- Backend: `app.middleware.register_rate_limit.limiter` exposed as module-singleton — reuse with own action key
- Frontend: `app/(auth)/layout.tsx` already wraps register card; step2 lives on same path
- Existing pattern for deferred email send: `session.info["post_commit_tasks"]` — reuse for verification email
- Existing pattern for rate-limit reset in tests: `_reset_register_rate_limiter` fixture in `conftest.py:212` — extend

## Out of Scope (Explicit Non-Goals)

- Phone/SMS verification
- Magic-link verification (code-only)
- Tenant invite-pin flow changes
- Password-reset flow changes
- Multi-tenant worker isolation for verification mail
- Resend cooldown notification UI (text "try again in N seconds" is enough)

## Acceptance Criteria

- `POST /api/auth/register/send-code` returns 202 with `{ email_sent: true }`; never leaks whether the email is registered.
- `POST /api/auth/register/verify-code` returns 200 + AuthResponse on valid code, 401 with discriminator `code_invalid` / `code_expired` on bad code.
- `POST /api/auth/register/resend-code` returns 202; rate-limited separately from send.
- Login response includes `email_verified: bool`; existing `/me` shape unchanged but adds the field.
- Tenant creation / join / event-post return 403 with discriminator `email_not_verified` when `email_verified_at IS NULL`.
- Frontend register is a 2-step wizard; OTPField auto-submits on 6 digits.
- Banner shown when logged in with `email_verified === false`; banner has "Resend code" button that re-opens the wizard flow against the user's email.
- All existing users backfilled `email_verified_at = NULL`; their next login shows banner and forces re-verify.
- ABC `EmailSender` with `is_configured()`, `send(message)`, and abstract `build_message(**ctx)`; both `PasswordResetEmailSender` and `VerificationCodeEmailSender` are subclasses.
- New `backend/tests/test_email_verification.py` covers: code gen / 6-digit / expiry / wrong code / already-used / rate-limit / unverified-guard / SMTP-disabled-no-crash.
- Frontend test `register-otp.test.tsx` covers: step1 form, send-code API call, step2 OTP, verify-code API call, wrong-code error, resend, banner display on `/me` payload.

## Risks

| Risk | Mitigation |
|---|---|
| SMTP off in dev → users cannot register | Service no-ops if `is_configured()` returns false; backend still issues JWT if SMTP fails (`is_configured=False` means "don't send mail, but still create code row for in-DB state"); document clearly. |
| 6-digit collision | 1M space + 15-min window; collision is acceptable, treat second use of code as `code_invalid`. |
| Race: two parallel verify-code calls with same code | Claim via `UPDATE ... WHERE code_hash = ... AND used_at IS NULL` (single row affected). |
| Test parallelization: in-process rate limiter leaks across tests | Existing `_reset_register_rate_limiter` fixture handles `register`; extend to reset `send_code` / `resend_code` buckets too. |
| Frontend banner breaks `/login` redirect | Banner only renders after `useAuth().user` exists; `isLoading` guard already in `AppLayoutContent`. |
| Migration on existing data | `email_verified_at` is NULL-able, default NULL; safe additive change. |
| Legacy tests referencing `/register` fail | Update `test_register_join_atomic.py` and `register-direct.test.tsx` to new endpoints; one atomic PR. |

## Verification Commands (single-shot gate)

```bash
# Backend
cd backend
ruff check .
pytest -x --tb=short

# Migration dry-run
alembic upgrade head --sql  # head only, no apply
alembic downgrade base --sql

# Frontend
cd ../frontend
bun run lint
bun test
```
