# Phase 04 — Frontend Banner + Write-path Blocking + i18n

**Priority:** P1
**Status:** Pending
**Description:** Persistent banner on app shell when `user.email_verified === false`. Write-path mutations (tenant create / join, event post, vote) show a blocking UI when triggered by unverified users instead of silently failing. Add i18n keys.

## Context Links

- Phase 03: [`./phase-03-frontend-wizard.md`](./phase-03-frontend-wizard.md)
- App shell layout: [`frontend/app/(app)/layout.tsx`](../../frontend/app/(app)/layout.tsx)
- Existing mutation patterns: `frontend/app/(app)/t/new/...`, `frontend/app/(app)/t/[tenantId]/events/...`

## Key Insights

- The backend rejects unverified writes with `403 email_not_verified`. The frontend should:
  1. Catch the 403 in the API layer and either redirect to a `/verify-email` page or re-open the OTP wizard.
  2. Render a global banner that links to `/verify-email` for the user.
- A banner in `app/(app)/layout.tsx` runs once on every authenticated render. Cheap if guarded by `user?.email_verified === false`.
- The "verify-email" route is a stripped-down version of step2: enter email (pre-filled) → enter 6 digits → success → back to where they were.
- i18n keys go in `en/auth.ts` + `vi/auth.ts` following the existing `auth.*` namespace. Existing key naming uses `auth.<area>.<subkey>` (`auth.field.email`, `auth.action.login`).

## Requirements

### Functional — Banner

- New component `frontend/app/(app)/components/EmailVerificationBanner.tsx`.
- Renders only when `user && !user.email_verified`.
- Shows: "Please verify your email to unlock all features. [Resend code] [Verify now]".
- "Resend code" calls `authApi.resendCode({ email: user.email })`; on 429 → toast; on 202 → toast "code sent".
- "Verify now" navigates to `/verify-email`.
- Auto-navigates to `/verify-email` once on first render after login (via query param `?verify=1` set by login response OR a `useEffect` that checks a localStorage flag set right after login). Simpler: just expose the link; no auto-navigate.

### Functional — `/verify-email` page

- `frontend/app/(app)/verify-email/page.tsx` (or `(app)/verify-email/page.tsx`).
- Reads `user.email` from `useAuth`.
- If `user.email_verified === true` → redirect to `/`.
- Otherwise: show the same step2 UI from the register wizard (extract shared `OTPField` block into a reusable `<VerifyCodeForm email={...} onSuccess={...} />` component).
- On success: `router.refresh()` to re-fetch `/me` with `email_verified=true`; redirect to `/` or wherever `?next=` says.

### Functional — Mutation blocking

- Tenant create (`frontend/app/(app)/t/new/page.tsx` or wherever it lives): wrap submit in try/catch — on `ApiError(403, "email_not_verified")` → toast + `router.push("/verify-email")`.
- Tenant join: same pattern.
- Event post: same pattern.
- Vote: same pattern.
- Centralize: a small helper `withVerifiedGuard(apiCall: () => Promise<T>): Promise<T>` that re-raises on other errors, but on this 403 returns a sentinel error. Caller branches on sentinel → navigate + toast. Keep it simple — duplication is acceptable for 3 places.

### Functional — i18n

`frontend/lib/i18n/locales/en/auth.ts` + `vi/auth.ts` — add:

| Key | en | vi |
|---|---|---|
| `auth.verify.title` | Verify your email | Xác minh email của bạn |
| `auth.verify.subtitle` | Enter the 6-digit code we sent to {email} | Nhập mã 6 chữ số đã gửi tới {email} |
| `auth.verify.codeLabel` | Verification code | Mã xác minh |
| `auth.verify.resend` | Resend code | Gửi lại mã |
| `auth.verify.resendCooldown` | Resend in {secs}s | Gửi lại sau {secs} giây |
| `auth.verify.submit` | Verify | Xác minh |
| `auth.verify.invalidCode` | Wrong code. Try again. | Mã sai. Thử lại. |
| `auth.verify.expired` | Code expired. We sent a new one. | Mã đã hết hạn. Mã mới đã được gửi. |
| `auth.verify.bannerText` | Verify your email to unlock all features. | Xác minh email để sử dụng đầy đủ tính năng. |
| `auth.verify.bannerAction` | Verify now | Xác minh ngay |
| `auth.verify.blockedWrite` | Verify your email to continue. | Vui lòng xác minh email để tiếp tục. |
| `auth.success.emailVerified` | Email verified. | Email đã được xác minh. |
| `auth.error.codeInvalid` | Wrong code. Try again. | Mã sai. Thử lại. |
| `auth.error.codeExpired` | Code expired. | Mã đã hết hạn. |
| `auth.error.emailNotVerified` | Verify your email first. | Vui lòng xác minh email trước. |
| `auth.error.tooManyRequests` | Too many requests. Try again in a minute. | Quá nhiều yêu cầu. Thử lại sau 1 phút. |

## Related Code Files

### Create

- `frontend/app/(app)/components/EmailVerificationBanner.tsx`
- `frontend/app/(app)/verify-email/page.tsx`
- `frontend/components/VerifyCodeForm.tsx` — shared OTP block extracted from `register/page.tsx` step2.

### Modify

- `frontend/app/(app)/layout.tsx` — mount `<EmailVerificationBanner />` after `useAuth().user` resolves.
- `frontend/app/(app)/t/new/page.tsx` (or `frontend/app/(app)/t/new/__tests__/create.test.tsx`) — guard with 403 branch.
- `frontend/app/(app)/t/[tenantId]/events/...` — guard event post + join.
- `frontend/app/(app)/t/[tenantId]/telegram-link/__tests__/...` — verify still works for share flow.
- `frontend/lib/i18n/locales/en/auth.ts` — add 15 keys.
- `frontend/lib/i18n/locales/vi/auth.ts` — add 15 keys.
- `frontend/app/(auth)/register/page.tsx` — refactor step2 to use `<VerifyCodeForm>`.

## Implementation Steps

### TDD: Tests Before

1. Write `EmailVerificationBanner.test.tsx::test_renders_when_email_verified_false` (mock `useAuth`).
2. Write `EmailVerificationBanner.test.tsx::test_does_not_render_when_email_verified_true`.
3. Write `EmailVerificationBanner.test.tsx::test_resend_button_calls_resend_code`.
4. Write `verify-email.test.tsx::test_redirects_when_already_verified`.
5. Write `verify-email.test.tsx::test_renders_otp_form_when_unverified`.
6. Write `verify-email.test.tsx::test_submit_calls_verify_code_and_redirects_on_success`.
7. Write `t/new/__tests__/create.test.tsx::test_create_tenant_redirects_to_verify_email_on_403` (mock API).
8. Write `t/[tenantId]/__tests__/join.test.tsx::test_join_redirects_to_verify_email_on_403`.
9. Write `i18n.test.ts` extension: assert each new key exists in both en + vi.

Run → RED.

### Implementation

10. Extract shared `VerifyCodeForm` component (move step2 logic out of `register/page.tsx`).
11. Refactor `register/page.tsx` to consume `<VerifyCodeForm>` for step2.
12. Implement `EmailVerificationBanner` component.
13. Implement `verify-email/page.tsx`.
14. Mount banner in `app/(app)/layout.tsx`.
15. Update mutation call sites (tenant create, join, event post, vote) with the 403 branch.
16. Add i18n keys.

### TDD: Tests After

17. Run `bun test` → expect GREEN.
18. Run `bun run lint` → expect GREEN.

### Refactor

19. If the 403 branch is repeated >3 times, lift to a helper in `lib/api.ts`:
    ```ts
    export async function withVerifiedGuard<T>(fn: () => Promise<T>): Promise<T> {
      try {
        return await fn();
      } catch (err) {
        if (err instanceof ApiError && err.status === 403 && err.message === "email_not_verified") {
          throw new EmailNotVerifiedClientError();
        }
        throw err;
      }
    }
    ```

## Success Criteria

- Banner renders on `/t/*` when `email_verified=false`; absent when true.
- `/verify-email` page works: enter email + 6 digits → success → redirect.
- Mutations return user to `/verify-email` with a toast instead of a silent failure.
- All 15 i18n keys present in en + vi; tests assert their existence.
- `bun test` → all green.
- `bun run lint` → no errors.

## Risk Assessment

| Risk | Mitigation |
|---|---|
| Banner flickers during `useAuth().isLoading` | Guard render with `if (isLoading) return null;` before checking `user`. |
| Mutation sites missed | Grep for `POST` / `mutate` / `Promise<...>` in mutation paths and audit each. |
| `/verify-email` page gets hit by ghost users (no token) | `app/(app)/layout.tsx` already redirects unauthenticated to `/login`; verify-email lives under `(app)` so it inherits. |
| Cooldown timer leaks across navigation | `useEffect` cleanup clears the `setInterval`. |
| Existing `register-direct.test.tsx` removed but `bun test` still picks it up | Delete file before commit. |

## Security Considerations

- Banner must not leak whether the email is verified to third parties; it only shows on the user's own session.
- Resend button hits a route that already rate-limits per email; no extra protection needed.
- `verify-email` page should not allow an attacker to verify an email they don't own: the `verify-code` endpoint already requires the code, and the code is sent to the email owner. No additional check needed.

## Next Steps

Phase 05: red-team review, validation gate, full test pass.