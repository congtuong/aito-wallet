# Email Verification Banner

## Overview
The warning strip mounted on the authenticated app shell when the signed-in
user has not verified their email yet. It stays visible until verification
completes and offers a resend button plus a direct link to the verify page.

## Interface
- `EmailVerificationBanner` — the exported component; the only public symbol
  in this directory.
- `RESEND_COOLDOWN_SEC` — the resend cooldown in seconds (60).

## Invariants
- The banner renders nothing while the auth state is still loading, when
  there is no user, or when `user.email_verified` is true. It must not
  flash on a verified account.
- The resend is blocked while the cooldown is running or a resend is already
  in flight.
- The cooldown ticks down once per second and never goes below zero.
- A `429` from the backend is reported as the "too many requests" message;
  every other failure is reported as a generic resend failure. The backend
  rate-limits the resend route per email.
- The verification link points at `/verify-email`.

## Side Effects
- Calls `authApi.resendCode({ email: user.email })` over the network.
- Shows success and error toasts via `sonner`.
- Runs a one-second interval for the cooldown and clears it on unmount.

## Verification
- Run: `cd frontend && bun test`
