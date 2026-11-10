# Verify Email (`(auth)` group)

## Overview
The standalone email verification page at `/verify-email`. It is reached
from the app-shell banner, or after a `403` on a write mutation. The user is
already signed in — the page only enters the 6-digit code and sends them
back where they were going.

## Interface
- `VerifyEmailPage` — default export; owns the code, the submit state, and
  the resend cooldown.
- `CODE_LENGTH` — the expected code length (6).
- `RESEND_COOLDOWN_SEC` — the resend cooldown in seconds (60).
- `handleVerify()` — verifies the entered code.
- `triggerResend()` — requests a new code.
- `handleBoxChange(idx, raw)` — writes one digit into the code and advances
  the focus.
- `handleKey(idx, event)` — moves the focus back on Backspace in an empty
  box.
- `inputsRef` — ref array holding the six input elements.

## Invariants
- The verification goes through the auth context's `verifyCode`, not
  `authApi.verifyCode` directly. The context updates `user`, and the app-shell
  banner reads `user.email_verified` — calling the raw API would leave the
  context stale and the banner would stay on screen.
- The password and confirm-password fields are sent empty. The backend treats
  an empty password as "do not overwrite the existing hash", and the
  match-check is a no-op when both fields are empty.
- The code is exactly 6 digits. The submit runs automatically once the last
  digit lands.
- Only the last entered character of a box is kept, and any non-digit is
  discarded.
- A `code_invalid` clears the code and refocuses the first box. A
  `code_expired` clears the code, refocuses the first box, and triggers a
  resend. An `email_taken` means the address is already verified, so the
  page bounces home.
- The cooldown ticks down once per second and blocks a second resend.
- An unauthenticated visitor is redirected to `/login`; an already-verified
  one is redirected to `/`.

## Side Effects
- Calls `verifyCodeFromAuth({ email, code, password, confirm_password, name })`
  and `sendCode({ email, name })` over the network.
- Shows success and error toasts via `sonner`.
- Navigates to `/` after a successful verification and to `/login` when the
  session is missing.
- Runs a one-second interval for the cooldown and clears it on unmount.

## Verification
- Run: `cd frontend && bun test`
