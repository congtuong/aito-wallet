# Register

## Overview
The two-step registration wizard at `/register`. Step one collects the
account details and emails a 6-digit code; step two verifies the code and
creates the account. The page is also the landing surface for the
ghost-member share flow: a member who signed in with a PIN arrives here to
turn that guest session into a real account.

When the URL carries `share_token` and `tenant_id`, the backend performs an
atomic register-and-join, and the page routes the new member into the
Telegram-link onboarding step instead of the plain tenant picker.

## Interface
- `RegisterPage` — default export; wraps `RegisterPageInner` in a `Suspense`
  boundary with a spinner fallback.
- `RegisterPageInner` — the wizard body; owns the two steps, the form state,
  the pending claim, and the submit handlers.
- `handleStep1(event)` — validates the form, calls `sendCode({ email, name })`
  and moves to the code step.
- `handleVerify()` — calls `verifyCode(...)` with the code plus every
  share-context field and branches on the response.
- `handleResend()` — re-sends the verification code and restarts the
  cooldown.
- `CODE_LENGTH` — the expected verification code length (6).
- `RESEND_COOLDOWN_SEC` — the resend cooldown in seconds (60).
- `step` — the wizard state, either `"form"` or `"code"`.
- `pendingClaim` / `claimPhone` — the ghost-member claim read from storage;
  `claimPhone` is the number the new account must carry for the backend to
  link the ghost row.
- `emailTaken` — state flag that shows the "this email already has an
  account" notice with a link to sign in.

## Invariants
- Step one requires name, email, password, and password confirmation. The
  password must be at least 6 characters and the two entries must match.
- The PIN field is validated to exactly 6 digits whenever it is filled in.
- The code step only submits once all 6 digits are entered.
- The resend cooldown is 60 seconds and is enforced both by the UI — while
  it runs, the resend button is replaced by a countdown label
  (`auth.verify.resendIn`) — and by the handler's early return.
- The pending claim belongs to exactly one group. If the claim's tenant id
  differs from the URL's tenant id, the claim is cleared and ignored — it
  must never leak into an unrelated signup.
- The phone is prefilled from the pending claim, never from the URL — a phone
  number in the address bar is PII and leaks into browser history.
- `ghost_token` is sent only when a pending claim exists; it proves the
  caller is the member the portal identified, so the backend can hand that
  member's row over to the new account even when the row carries no phone.
- The share context requires both `share_token` and `tenant_id`. Without
  both, the phone and PIN fields stay hidden and the flow is a plain signup.
- The pending claim is cleared once the account is created and the ghost row
  is linked — it has done its job.

## Side Effects
- Calls `sendCode({ email, name })` and `verifyCode({ email, code, password,
  confirm_password, name, phone?, share_token?, tenant_id?, pin?, ghost_token? })`
  over the network.
- Reads and writes the pending claim in storage via `getPendingClaim()` and
  `clearPendingClaim()`.
- Reads the current access token via `getAccessToken()` to build the
  `ghost_token` claim proof.
- Navigates to `/t/{tenant_id}/telegram-link` after a share-flow
  registration, otherwise to `/t/new`.
- Shows toasts for every error branch, including `pin_required`,
  `code_invalid`, `code_expired`, `email_taken`, `invalid_share_token`, and
  `429`.
- Runs a GSAP step-transition animation on each wizard step change.

## Verification
- Run: `cd frontend && bun test`
