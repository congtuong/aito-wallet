# Auth

## Overview
The sign-in surface of the application. It currently holds the Google sign-in
entry point used by the login and share pages.

## Interface
- `ContinueWithGoogleButton` — props `{ shareContext?: ShareContext }`, where
  `ShareContext` is `{ share_token?, tenant_id?, pin? }`.
- `ContinueWithGoogleButtonProps` — the props contract.

## Invariants
- The button renders a **static `<a>`** pointing at
  `/api/auth/google/login`, not a button that performs a client-side
  navigation. The full page navigation is required to trigger Google's 302
  redirect dance; an SPA-style submit would break the redirect chain.
- Only the share-context values that are actually present are appended to the
  query string; an absent value must not be sent as an empty parameter.
- The parameter order is `share_token`, `tenant_id`, `pin`.
- The label comes from the locale translator (`auth.action.googleLogin`).

## Side Effects
- A click performs a full-page navigation to the backend's Google login
  endpoint, which redirects to Google and back.
- No client-side state, no API client call, no storage writes.

## Verification
- Run: `cd frontend && bun test`
