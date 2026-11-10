# Reset Password

## Overview
The password reset page at `/reset-password`. It consumes the `token` query
parameter handed out by the reset mail and lets the user set a new password.
A missing or invalid token never renders the form — the page shows an
invalid-token state and points back at `/forgot-password`.

## Interface
- `ResetPasswordPage` — default export; wraps `ResetPasswordForm` in a
  `Suspense` boundary.
- `ResetPasswordForm` — the form body; reads `token` from the query string
  and owns the password/confirm state.
- `handleSubmit(event)` — validates the token and the password pair, then
  calls `authApi.resetPassword({ token, new_password })`.
- `token` — the reset token from `?token=`.
- `isSubmitted` — state flag that swaps the form for the success state.
- `isLoading` — in-flight flag used to disable the submit button.

## Invariants
- A missing token renders the invalid-token state; the form is never
  reachable without one. The effect also raises the error toast once.
- The password must be at least 6 characters.
- The password and its confirmation must match.
- Both fields are required; the request is not sent when either is empty.
- The reset token travels in the request body, never in the URL — it
  arrives via the query string but is not written anywhere else.

## Side Effects
- Calls `authApi.resetPassword({ token, new_password })` over the network.
- Shows success and error toasts via `sonner`.
- Renders a CSS enter animation on the success state.

## Verification
- Run: `cd frontend && bun test`
