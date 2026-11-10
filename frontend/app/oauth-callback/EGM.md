# OAuth Callback

## Overview
The bridge page at `/oauth-callback`. It consumes the cookies and query
string that the backend's `/api/auth/google/callback` redirect leaves
behind, persists the session, and routes the user into the tenant context.

The page lives outside the `(auth)` and `(app)` route groups on purpose: it
must not inherit the app shell, and it needs only the root layout's
providers.

## Interface
- `OAuthCallbackPage` — default export; wraps `OAuthCallbackInner` in a
  `Suspense` boundary with a spinner fallback.
- `OAuthCallbackInner` — the bridge body; reads the cookies and query
  params, saves the session, and navigates.

## Invariants
- The access token, the refresh token, and the user id must all be present.
  If any is missing the page redirects to `/login?error=oauth_failed` instead
  of saving a partial session.
- A failed `saveSession` also lands on `/login?error=oauth_failed`.
- When the redirect carries a tenant id the user continues into
  `/t/{tenantId}/telegram-link` — the share-flow continuation. Otherwise
  they land on `/t/new`, where they create or pick a group; the group list
  itself lives in the app sidebar, and there is no `/t` route.
- The effect is cancellation-safe: a `cancelled` flag prevents the
  navigation from firing after the component unmounts.
- The session tokens are read from cookies, never from a client-side store
  the page writes itself.

## Side Effects
- Reads the `token` and `refresh_token` cookies.
- Calls `saveSession({ access_token, refresh_token, user_id, name, email,
  tenant_id?, member_id? })` over the network and persists the session.
- Navigates to `/t/{tenantId}/telegram-link`, `/t/new`, or
  `/login?error=oauth_failed`.

## Verification
- Run: `cd frontend && bun test`
