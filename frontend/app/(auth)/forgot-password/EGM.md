# Forgot Password

## Overview
The password-reset request page at `/forgot-password`. It collects the
account email, asks the backend for a reset link, and swaps the form for a
confirmation state once the request succeeds. It deliberately does not
reveal whether the address exists — the backend owns that decision.

## Interface
- `ForgotPasswordPage` — default export; owns the form state and the
  submitted state.
- `handleSubmit(event)` — validates that an email was entered, calls
  `authApi.forgotPassword(email)`, and flips to the confirmation view.
- `isSubmitted` — state flag that switches the render from the form to the
  "check your inbox" confirmation.
- `isLoading` — in-flight flag used to disable the submit button.

## Invariants
- The email field is required; an empty submit is rejected client-side with
  the `auth.validation.requiredFields` toast before any network call.
- The submit button is disabled while the request is in flight, so a double
  submit cannot fire two reset mails.
- On success the page shows a confirmation and a link back to `/login`. The
  user stays on the same route; no redirect happens.
- The confirmation copy is identical for existing and unknown addresses — the
  page must not become an account-enumeration oracle.

## Side Effects
- Calls `authApi.forgotPassword(email)` over the network.
- Shows a success or error toast via `sonner`.
- Triggers a CSS enter animation on the confirmation state.

## Verification
- Run: `cd frontend && bun test`
