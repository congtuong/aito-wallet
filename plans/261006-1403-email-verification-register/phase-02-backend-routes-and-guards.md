# Phase 02 — Backend Routes, Guards, Legacy Removal

**Priority:** P1
**Status:** Pending
**Description:** Three new routes replace legacy `/register`. Write-path services reject unverified users. Legacy tests are migrated.

## Context Links

- Phase 01: [`./phase-01-backend-foundation.md`](./phase-01-backend-foundation.md)
- Existing router: [`backend/app/routers/auth.py`](../../backend/app/routers/auth.py)
- Existing schemas: [`backend/app/schemas/auth.py`](../../backend/app/schemas/auth.py)
- Existing service: [`backend/app/services/auth/service.py`](../../backend/app/services/auth/service.py)
- Tenants service (for guards): `backend/app/services/tenants/service.py`

## Key Insights

- The existing `/api/auth/register` returns `AuthResponse` with JWT pair. New flow splits this into two steps; the JWT pair now comes from `verify_code_and_create_user` on success.
- `AuthService.register()` is reused inside `verify_code_and_create_user` only for the atomic join (`share_token`/`tenant_id` path). The user row is created by the verification service directly, so `AuthService.register` loses its user-create responsibility but keeps the join helper. We rename the join helper into a thin private function to avoid drift.
- `requires_verified_email` is a FastAPI dependency that returns the current user or raises `EmailNotVerifiedError` (mapped to 403). Reusable on any router that mutates tenant state.
- The legacy `REGISTER_LIMIT` (5/hr/IP) bucket is no longer useful: send-code is keyed on email, not IP. We delete the IP-keyed bucket in this phase so we don't have dead rate-limit lying around.

## Requirements

### Functional — Routes

- `POST /api/auth/register/send-code`:
  - body: `SendCodeRequest { email: EmailStr, name: str (2..120) }`.
  - Always: rate-limited `check_send_code(email)`.
  - Always: returns `202 { email_sent: true }` regardless of whether user existed.
  - Calls `VerificationService.send_code(...)`.
- `POST /api/auth/register/verify-code`:
  - body: `VerifyCodeRequest { email, code, share_token?, tenant_id?, pin? }`.
  - Calls `VerificationService.verify_code(...)`.
  - On success: returns `AuthResponse` (JWT pair, user_id, name, email, tenant_id?, member_id?).
  - Errors: `CodeInvalidError → 401 code_invalid`; `CodeExpiredError → 401 code_expired`; `EmailAlreadyRegisteredError → 401 email_taken`; `PinRequiredError → 400 pin_required`.
- `POST /api/auth/register/resend-code`:
  - body: `ResendCodeRequest { email: EmailStr }`.
  - Rate-limited `check_resend_code(email)`.
  - Calls `VerificationService.resend_code(...)`.
  - Always returns `202 { email_sent: true }`.

### Functional — Schema updates

- Add `SendCodeRequest`, `VerifyCodeRequest`, `ResendCodeRequest`, `EmailDispatchResponse`.
- Existing `RegisterRequest` is **kept** as a private internal type used only by tests (or deleted — call it in code review).

### Functional — User response

- `UserResponse` adds `email_verified: bool` derived from `email_verified_at is not None`. `email_verified_at` itself is not exposed (no need).
- `/me` returns the new field. Existing callers that ignore unknown fields stay green.

### Functional — Guard dependency

- `requires_verified_email(current_user: Annotated[User, Depends(get_current_user)]) -> User`:
  - if `current_user.email_verified_at is None`: raise `EmailNotVerifiedError`.
  - else: return `current_user`.
- Mapped in `routers/auth.py` (or new `dependencies.py`) to `403 email_not_verified`.

### Functional — Service guards

Apply `requires_verified_email` to:
- `POST /api/tenants` (create tenant)
- `POST /api/tenants/join` (join tenant via invite_code or share_token)
- `POST /api/events` (create event)
- `POST /api/events/{id}/votes` (vote on event) — voting is a write
- `POST /api/tenants/{id}/transfer-requests` — consider; read is fine

Read routes (`GET /api/tenants`, `GET /api/events`, `GET /me`) do NOT get the guard.

### Functional — Legacy removal

- Remove `POST /api/auth/register` route from `routers/auth.py`. Tests in `test_register_join_atomic.py` that call it are migrated in this phase.

## Related Code Files

### Create

- `backend/app/dependencies.py` (if doesn't exist) — `requires_verified_email` dependency.
- `backend/app/services/auth/cleanup.py` — `run_cleanup_unverified_users` ARQ wrapper.

### Modify

- `backend/app/tasks/worker.py` — add `cleanup_unverified_users` to `WorkerSettings.cron_jobs`. Schedule: `hour={1}` (every hour at minute 0). Reuses ARQ infra already present for notification outbox.
- `backend/app/routers/auth.py` — 3 new routes; remove legacy `/register`; add `/me` field.
- `backend/app/schemas/auth.py` — new request types; `UserResponse.email_verified`.
- `backend/app/services/auth/service.py` — split `register` into helpers; keep join helper; remove `SmtpPasswordResetEmailSender` instantiation.
- `backend/app/services/tenants/service.py` — guard create / join.
- `backend/app/services/events/...` — guard create / vote (find the right service file).
- `backend/app/middleware/register_rate_limit.py` — remove `check_register` and `REGISTER_LIMIT`/`REGISTER_WINDOW` if no other route uses them (verify with grep).
- `backend/tests/conftest.py` — extend `_reset_register_rate_limiter` fixture if new buckets added (already covered since same `limiter`).
- `backend/tests/test_register_join_atomic.py` — rename / replace tests with new send-code + verify-code atomic flow.

## Implementation Steps

### TDD: Tests Before

1. Write `test_email_verification.py::test_send_code_route_returns_202` (`async_client` posts, asserts 202 + body).
2. Write `test_email_verification.py::test_send_code_rate_limited_returns_429` (6th call).
3. Write `test_email_verification.py::test_verify_code_route_returns_tokens_on_success`.
4. Write `test_email_verification.py::test_verify_code_wrong_code_returns_401_code_invalid`.
5. Write `test_email_verification.py::test_verify_code_expired_returns_401_code_expired`.
6. Write `test_email_verification.py::test_verify_code_already_verified_returns_401_email_taken`.
7. Write `test_email_verification.py::test_resend_code_route_returns_202`.
8. Write `test_email_verification.py::test_legacy_register_route_returns_404`.
9. Write `test_email_verification.py::test_user_me_includes_email_verified_false_after_login_for_existing_user` (existing user, no verify yet → banner state).
10. Write `test_guards.py::test_create_tenant_blocked_for_unverified_user` (or extend existing tenant test).
11. Write `test_guards.py::test_join_tenant_blocked_for_unverified_user`.
12. Write `test_guards.py::test_create_event_blocked_for_unverified_user`.
13. Write `test_guards.py::test_verified_user_can_create_tenant` (positive control).
14. Write `test_cleanup_cron.py::test_cron_runs_cleanup_hourly` (call `cleanup_unverified_users` directly; mock ARQ entry; assert runs cleanly).
15. Write `test_cleanup_cron.py::test_cleanup_idempotent_on_empty_table` (run twice, second returns 0).

Run all → RED.

### Implementation

14. Update `schemas/auth.py`: add `SendCodeRequest`, `VerifyCodeRequest`, `ResendCodeRequest`, `EmailDispatchResponse`; add `email_verified: bool` to `UserResponse`.
15. Update `routers/auth.py`:
    - Delete `POST /register` route.
    - Add 3 new routes with proper status codes + error mapping.
    - Update `/me` route to populate `email_verified`.
16. Add `requires_verified_email` dependency in `backend/app/dependencies.py`.
17. Update `services/tenants/service.py` — guard create + join.
18. Update `services/events/...` — guard create + vote (find owning file first; if nested, find the public service).
19. Update `middleware/register_rate_limit.py` — delete `check_register` if dead, or keep for non-auth routes if reused. Verify with grep.
20. Register `cleanup_unverified_users` cron in `WorkerSettings.cron_jobs`:
    ```python
    CronJob(
        name="cleanup_unverified_users",
        coroutine=run_cleanup_unverified_users,
        hour={1}, minute={0},  # daily at 01:00 UTC
        ...
    )
    ```
    `run_cleanup_unverified_users` is a thin wrapper in `backend/app/services/auth/cleanup.py` that opens `async_session()` and calls `VerificationService.cleanup_unverified_users(retention_hours=24)`. Pattern matches `process_notification_outbox` (`backend/app/services/notifications/worker.py:71`).

### TDD: Tests After

21. Run new tests → expect GREEN.
22. Migrate `test_register_join_atomic.py`:
    - Replace `test_register_with_share_token_pin_required_returns_400` with the verify-code path.
    - Replace direct-signup tests with send-code → verify-code flow.
    - Replace `direct-signup@example.com` tests with the new wizard.
23. Run full backend test suite `pytest -x` — expect green.

### Refactor

24. Inline the atomic join helper so the code path through `verify_code` and `register` are no longer duplicated.

## Success Criteria

- `POST /api/auth/register` returns `404`.
- `POST /api/auth/register/send-code` returns `202`.
- `POST /api/auth/register/verify-code` returns `200` + tokens.
- Tenant create / join returns `403 email_not_verified` when caller is unverified.
- `GET /me` returns `email_verified: false` for users with `email_verified_at IS NULL`.
- `pytest backend/tests/ -x` → all green (new + migrated + existing unrelated).

## Risk Assessment

| Risk | Mitigation |
|---|---|
| Existing tests that don't import new fixtures fail | Run full suite after each migration step; fix imports / fixtures. |
| Guard over-applies — blocks reads | Only mount guard on POST / PATCH / DELETE routes; not on GETs. |
| Guard under-applies — write path missed | After implementation, grep all POST/PATCH/DELETE handlers and confirm each guarded route uses `Depends(requires_verified_email)` or call site raises. |
| Atomic claim race in concurrent verify | Single `UPDATE` with `WHERE` claim — already proven in phase 1 test. |
| `test_register_join_atomic.py` failure cascades | Migrate file before merge; do not leave half-converted. |

## Security Considerations

- `verify-code` carries the password in plain text over the wire (HTTPS in prod). Same as legacy register — no regression.
- `email_taken` discriminator is fine because it only fires after the caller has supplied a valid email + correct code; an attacker can't enumerate emails.
- `requires_verified_email` raises before any side-effect in the guarded endpoint; idempotent.
- Rate-limit on `verify_code` is implicit: attacker must hold the correct 6-digit code, which is bound to the email bucket.

## Next Steps

Phase 03: frontend wizard rewrite. `/register` becomes 2-step with `OTPField`.