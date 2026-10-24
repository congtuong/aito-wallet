# Phase 03 — Frontend Wizard (2-step register, OTPField)

**Priority:** P1
**Status:** Pending
**Description:** Rewrite `frontend/app/(auth)/register/page.tsx` as a 2-step wizard. Step1 collects name/email/password (and optional pin for share flow) and calls `send-code`. Step2 shows Base UI `OTPField` and calls `verify-code` on completion. The page keeps the existing share-link and pin-required behaviors.

## Context Links

- Phase 02: [`./phase-02-backend-routes-and-guards.md`](./phase-02-backend-routes-and-guards.md)
- Current register page: [`frontend/app/(auth)/register/page.tsx`](../../frontend/app/(auth)/register/page.tsx)
- Current test: [`frontend/app/(auth)/register/__tests__/register-direct.test.tsx`](../../frontend/app/(auth)/register/__tests__/register-direct.test.tsx)
- `useAuth` API: [`frontend/lib/context/auth.tsx`](../../frontend/lib/context/auth.tsx)
- API register shim: [`frontend/lib/api.ts`](../../frontend/lib/api.ts)
- `OTPField` source: `frontend/node_modules/@base-ui/react/otp-field/`

## Key Insights

- The current page is a single-form with optional `showPin` flag revealed on `pin_required`. The new page is a 2-step state machine. The pin field lives on step1 (no separate step) because the discriminator still fires on the same path.
- `OTPField.Root` from Base UI takes `maxLength={6}` and a value/onChange pair. Auto-submit fires in an `useEffect` watching `code.length === 6 && !isSubmitting`.
- The page is wrapped in `<Suspense>` because it uses `useSearchParams`. Keep that wrapper.
- `useAuth.register(email, password, name, ...)` no longer exists; replace with `useAuth().sendCode({email, name})` and `useAuth().verifyCode({email, name, password, code, share_token?, tenant_id?, pin?})`.
- `lib/context/auth.tsx` change is needed to expose the two new methods. They call `authApi.sendCode()` / `authApi.verifyCode()` and persist tokens on `verifyCode` success via `saveSession(response)`.
- The existing test file mocks `useAuth.register` with `mockRegister`. The new test must mock `sendCode` and `verifyCode` instead. The redirect targets stay the same (`/t/new` for direct signup, `/t/<tenantId>/telegram-link` for share flow).

## Requirements

### Functional — `useAuth` (frontend/lib/context/auth.tsx)
- Remove `register` method.
- Add `sendCode: (input: { email: string; name: string }) => Promise<void>` — calls `authApi.sendCode(input)`; swallows 4xx but toasts errors.
- Add `verifyCode: (input: { email: string; code: string; share_token?: string; tenant_id?: string; pin?: string }) => Promise<AuthResponse>` — calls `authApi.verifyCode(input)`; on 200 returns response so caller can branch by tenant_id/member_id; calls `handleAuth(response)` to persist tokens.
- `saveSession` exposed as already is.

### Functional — `authApi` (frontend/lib/api.ts)
- Add `sendCode(data: SendCodeRequest): Promise<EmailDispatchResponse>` — POST `/api/auth/register/send-code`.
- Add `verifyCode(data: VerifyCodeRequest): Promise<AuthResponse>` — POST `/api/auth/register/verify-code`.
- Add `resendCode(data: ResendCodeRequest): Promise<EmailDispatchResponse>` — POST `/api/auth/register/resend-code`.
- Mark `register` / `registerJoin` as deprecated (or remove if no caller left after the wizard replaces them). Verify with grep.

### Functional — Types (frontend/lib/types.ts)
- `SendCodeRequest { email; name }`.
- `VerifyCodeRequest { email; code; share_token?; tenant_id?; pin? }`.
- `ResendCodeRequest { email }`.
- `EmailDispatchResponse { email_sent: boolean }`.
- `UserResponse` adds `email_verified: boolean`.

### Functional — Register page state
- `step: 'form' | 'code'`, `name`, `email`, `password`, `pin`, `code` (string of 6 chars), `isSubmitting`, `resendCooldownSec`.
- Step1 submit: validate name/email/password (≥6 chars), call `useAuth().sendCode({email, name})`. On success → `setStep('code')`. On 429 → toast "too many requests, try again in a minute".
- Step2:
  - Renders `OTPField.Root maxLength={6}` with 6 inputs.
  - On `code.length === 6` → call `useAuth().verifyCode(...)`.
  - On success: branch on response.tenant_id + response.member_id (share path) → `router.push(/t/<id>/telegram-link)`; else `router.push(/t/new)`. Toast success.
  - On 401 with `code_invalid`: clear `code` state, focus first input, toast "wrong code".
  - On 401 with `code_expired`: toast "code expired", call `useAuth().sendCode({email, name})` (no rate-limit on resend from this view if under 1/min).
  - "Resend" link with 60s cooldown decremented by `setInterval`.

### Non-Functional

- No new dependencies.
- Page is server-rendered first (Next.js 16 + App Router).
- Maintains existing pin-required share-flow UX: if the verify-code path returns `400 pin_required`, the page returns to step1 with the pin field revealed.
- i18n keys for new strings are added in phase 04 alongside the banner strings.

## Related Code Files

### Modify

- `frontend/app/(auth)/register/page.tsx` — full rewrite as 2-step.
- `frontend/app/(auth)/register/__tests__/register-direct.test.tsx` — rename to `register-otp.test.tsx`; rewrite.
- `frontend/lib/context/auth.tsx` — replace `register` with `sendCode` + `verifyCode`.
- `frontend/lib/api.ts` — add 3 endpoints; deprecate `register` / `registerJoin`.
- `frontend/lib/types.ts` — add request/response types.

## Implementation Steps

### TDD: Tests Before

1. Rename `register-direct.test.tsx` → `register-otp.test.tsx`.
2. Write `register-otp.test.tsx::test_renders_name_email_password_step1`.
3. Write `register-otp.test.tsx::test_step1_calls_send_code_on_submit` (mock `sendCode`, fire `fast` events).
4. Write `register-otp.test.tsx::test_step1_shows_pin_field_for_share_flow` (URL params include `share_token`).
5. Write `register-otp.test.tsx::test_step2_renders_six_otp_inputs` (after `sendCode` resolves, advance to step2).
6. Write `register-otp.test.tsx::test_step2_calls_verify_code_when_six_digits_entered` (fill 6 digits, fast-forward, assert `verifyCode` called once).
7. Write `register-otp.test.tsx::test_step2_pushes_to_telegram_link_on_share_flow_success` (response has `tenant_id + member_id`).
8. Write `register-otp.test.tsx::test_step2_pushes_to_t_new_on_direct_signup_success`.
9. Write `register-otp.test.tsx::test_wrong_code_shows_error_and_clears_inputs`.
10. Write `register-otp.test.tsx::test_resend_button_resets_cooldown_after_60s` (use `jest.useFakeTimers` or `bun:test` `useFakeTimers`).
11. Write `lib/api.test.ts` (extend) for `sendCode` / `verifyCode` / `resendCode` shape.

Run → RED.

### Implementation

12. Update `lib/types.ts` — add request/response; `UserResponse.email_verified`.
13. Update `lib/api.ts` — add 3 endpoints; mark `register` deprecated.
14. Update `lib/context/auth.tsx` — replace `register` with `sendCode` + `verifyCode`; keep `saveSession`.
15. Rewrite `app/(auth)/register/page.tsx`:
    - State: `step`, fields, `code`, `resendCooldownSec`, `isSubmitting`.
    - Step1: same fields as today + pin revealed if `shareToken` is set OR if the verify-code call returned `pin_required`.
    - Step2: `OTPField.Root` with 6 inputs, auto-submit effect, error + cooldown UI.
    - Pin-required branch: when `verifyCode` throws with `pin_required`, set `step='form'`, `showPin=true`, retain fields.
16. Verify `auth-api` useMock is wired correctly in tests (existing `jest.mock("@/lib/context/auth", ...)` block).

### TDD: Tests After

17. Run `bun test` → expect GREEN.
18. Run `bun run lint` → expect GREEN.

### Refactor

19. Lift the auto-submit effect into a small `useAutoSubmitWhenReady(code, onSubmit)` hook if reused (not in this phase; keep inline).
20. Ensure the `code` state is parsed from `OTPField.Root`'s `onValueChange` (Base UI passes the joined string).

## Success Criteria

- Visiting `/register` shows step1 form (no behavior change for existing fields).
- Filling step1 + submit → POST `/api/auth/register/send-code` → step2 visible.
- Filling 6 OTP digits → POST `/api/auth/register/verify-code` → redirect to `/t/new` (direct) or `/t/<id>/telegram-link` (share).
- Wrong code shows error + clears inputs.
- Share-flow with `pin_required` reveals pin field on step1.
- `bun test app/(auth)/register/__tests__/register-otp.test.tsx` → all green.
- `bun run lint` → no errors.

## Risk Assessment

| Risk | Mitigation |
|---|---|
| `OTPField` API drift between Base UI versions | Lock to `^<installed-version>` in `package.json`; verify import path with `node_modules/@base-ui/react/otp-field/index.d.ts`. |
| Test mocks for `bun:test` jest-compat fail | Existing register-direct.test.tsx already uses `jest.mock` / `jest.fn` with `bun:test`; pattern carries over. |
| Pin-required path can't return to step1 cleanly | Step1 component stays mounted; verify-code error branch sets `step='form'`. |
| Auto-submit double-fires on length==6 | Track `isSubmitting` guard inside the effect. |

## Security Considerations

- Password still sent in plaintext over HTTPS — same as legacy register.
- 6-digit code bound to email bucket; brute-force risk: 1M × 15min window = 60k/sec impossible rate; bucket caps at 5/hr so attacker gets at most 5 guesses before lockout.
- Frontend never renders the code in cleartext logs; `code` state is local React state.

## Next Steps

Phase 04: banner + write-path guards in mutations + i18n keys.
