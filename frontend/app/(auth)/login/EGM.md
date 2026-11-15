# Login

## Overview

The credential sign-in page at `/login`. It takes email and password,
authenticates through the shared auth context, and routes the user onward.
It also hosts the "Continue with Google" entry point, which needs the
share-flow context preserved so OAuth users land in the same merged-tenant
state as password users.

## Interface

- `LoginPage` — default export; wraps `LoginForm` in a `Suspense` boundary
  with a `null` fallback.
- `LoginForm` — the form body; owns the email/password state, the submit
  handler, and the share-context detection.
- `handleSubmit(event)` — validates the fields, calls `login(email, password)`,
  then navigates to the safe `next` target.
- `shareToken` / `tenantId` / `hasShareContext` — share-flow context read
  from `?share_token=` and `?tenant_id=`; forwarded to the Google button.

## Invariants

- Both email and password are required; an empty submit is rejected with the
  `auth.validation.emailPasswordRequired` toast before any network call.
- The submit button is disabled while the request is in flight.
- The `next` redirect target is only honoured when it is a same-origin path:
  it must start with `/` and must not start with `//`. Otherwise the target
  falls back to `/t/new`, the group picker. This blocks an open-redirect
  through the query string.
- `share_token` and `tenant_id` must both be present for the share context to
  count; a lone token is ignored.
- The password is never logged, stored, or put into the URL.

## Side Effects

- Calls `login(email, password)` from the auth context, which performs the
  network request and persists the session.
- Navigates with `router.refresh()` followed by `router.push` to the safe
  `next` target, or `/t/new` when there is no target.
- Shows success and error toasts via `sonner`.

## Verification

- Run: `cd frontend && bun test`
