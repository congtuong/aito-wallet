# Share PIN Sign-In

## Overview
The PIN entry page of the public ghost-member portal, served at
`/t/{tenantId}/share/pin`. A visitor who received a group invite link proves
their identity with a 6-digit PIN plus the identifier the group knows them
by, then gets a session back. The page also supports the legacy per-member
link shape (`?member_id=…`) that is still circulating in group chats.

Unlike the share landing page, this route performs an actual authentication:
it calls `authApi.ghostLogin`, persists the returned tokens, and records the
tenant as the last visited one so the authenticated shell can resolve the
active tenant later.

## Interface
- `SharePinPage` — default export; wraps `SharePinInner` in a `Suspense`
  boundary with a spinner fallback.
- `SharePinInner` — the page body; reads `tenantId` from `useParams`, the
  token from `?share_token=` or the stored mirror, and the legacy member id
  from `?member_id=`.
- `ERROR_TOAST_KEY` — map from backend error code to i18n toast key
  (`invalid_pin`, `locked`, `rate_limited`, `pin_required`, `archived`,
  `invalid_share_token`, `rate_limiter_unavailable`).
- `isLegacyLink` — derived flag: true when the URL carries a non-empty
  `member_id`.
- `shareToken` — resolved token: URL `?share_token=` first, then the
  `getShareToken(tenantId)` storage mirror.
- `tenantName` — display-only group name from `?name=`, falling back to the
  `share.tenantFallback` translation key.
- `handleSubmit(event)` — form submit handler; calls `authApi.ghostLogin` and
  branches on the result.

## Invariants
- The submit button stays disabled until the PIN is exactly 6 characters and
  an identifier is present. The handler re-checks the same condition.
- A legacy link (`?member_id=…`) posts `member_id`; every other link posts
  `phone`. The two identifier fields are never mixed.
- The share token is the authorization primitive. It is never written to
  `localStorage` here, never logged, and is only round-tripped through the
  URL or the cookie mirror managed by `lib/helpers/share-token`.
- The pending claim carries the phone number in storage, never in the URL — a
  phone number in the address bar leaks into browser history. The typed
  number wins; `result.member_phone` is the fallback for the legacy link.
- The lockout countdown starts from `lockedAt`, the moment the backend
  answered `423`, so the timer reflects the real lock event rather than a
  later re-render.
- A missing share token renders the "missing link" empty state instead of
  the form — the page never posts without a token.

## Side Effects
- Calls `authApi.ghostLogin(...)` over the network.
- Writes the session tokens through `setTokens(...)`, which the global
  `AuthProvider` picks up via the `auth-token-updated` event.
- Writes the last tenant id with `saveLastTenantId(tenantId)` and the pending
  ghost claim with `savePendingClaim({ phone, name, tenantId })` in
  `localStorage`.
- Navigates: ghost rows (no `user_id`) go to `/register?share_token=…&tenant_id=…`;
  members with an account go to `/t/{tenantId}/dashboard`.
- Shows toast feedback for success and for every mapped error code.
- Runs a GSAP entrance / per-field stagger / press-feedback animation scoped
  to the form element.

## Verification
- Run: `cd frontend && bun test`
