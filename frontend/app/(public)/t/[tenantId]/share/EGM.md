# Share Landing

## Overview
The public entry point of the ghost-member portal, served at
`/t/{tenantId}/share`. It validates the share token the invite link carries,
frames the group identity, and offers the two ways in: join the group
(register, or join directly when the visitor already has an account) or sign
in with a PIN.

The page is a two-column invitation on desktop: the group identity, a short
explanation of what the group space holds, and the product footer on the
left; the action card on the right. On a phone the hero, card, and feature
list stack in that order, so the action is never below a wall of copy — a
shared chat link is usually opened on a phone.

The primary CTA adapts to the visitor. A signed-in visitor who already
belongs to the group goes straight to their dashboard; everyone else gets the
join flow. A group that requires an invite PIN reveals the PIN field only
after the backend says so.

## Interface
- `TenantSharePage` — default export; wraps `ShareLandingInner` in a
  `Suspense` boundary with a spinner fallback.
- `InvitationShell` (`components/share/parts/InvitationShell.tsx`) — the page
  chrome. Takes `groupName` and renders the wordmark, hero, feature list and
  footer; `minimal` drops the hero/features for the missing-link and loading
  states, leaving the wordmark over one card.
- `ShareLandingInner` — the page body; reads `tenantId` from `useParams`
  and the token from `?share_token=`.
- `shareToken` — resolved once on mount via `captureShareTokenFromUrl`, then
  the `getShareToken(tenantId)` storage mirror.
- `hasToken` — true when a token was resolved; false renders the
  "missing link" empty state.
- `isMember` / `isReturningMember` — whether the signed-in user belongs to
  this group; drives the adaptive CTA.
- `needsPin` — whether the group demands an invite PIN.
- `tenantName` — display-only group name from `?name=`, falling back to the
  `share.tenantFallback` translation key.
- `handleJoin()` — join flow for visitors.
- `handleSignIn()` — sends the visitor to `/login` and back to this page.
- `handlePinSignIn()` — pushes `/t/{tenantId}/share/pin?share_token=…&name=…`
  (the PIN page) with the same share token, adding `name` only when a
  tenant name is known.
- `handleOpenDashboard()` — sends a returning member to the tenant dashboard.
- Subdirectories:
  - [PIN](./pin/EGM.md) — the PIN sign-in page for guests and members.

## Invariants
- **Server and the first client render must be identical.** The share token
  lives in the URL / localStorage / cookie and the auth session lives in
  localStorage; the server can see neither. Both are resolved in an effect
  (`tokenReady`, `hasCheckedSession`) and the page renders a neutral
  placeholder until they settle. Reading them during render made the server
  emit the missing-link card while the client emitted the invitation, which
  React reported as a hydration mismatch and re-rendered the tree.
- The token effect depends on the two query *values*, not the
  `searchParams` object: the router returns a fresh object per render and an
  object dependency re-runs the effect forever.
- The share token is captured from the URL on mount without stripping it from
  the address bar, so back / refresh / bookmark keep working.
- A first-visit recipient arrives with `?share_token=…` and an empty
  `localStorage`. Without the URL capture the page would show the "missing
  link" empty state and the recipient could never join.
- The token is held in component state, not re-read from storage on click,
  so the PIN button works before a storage mirror exists.
- A signed-in visitor uses `tenantApi.join` — the register endpoint creates an
  account and theirs already exists.
- `403` on join routes to `/verify-email`; `400 "Already a member"` routes
  to the dashboard; `400 "pin_required"` reveals the PIN field instead of
  failing.
- The tenant name comes from the admin's copy-link button. A tampered name
  is acceptable because the brand panel is informational only.
- The token is never logged and never stored in `localStorage` by this page
  directly — storage writes go through `lib/helpers/share-token`.

## Side Effects
- Calls `tenantApi.list()` to decide whether the signed-in visitor is already
  a member of this group.
- Calls `tenantApi.join({ share_token, tenant_id, pin })` when a signed-in
  visitor joins.
- Captures and mirrors the share token through
  `captureShareTokenFromUrl` / `getShareToken` / `clearShareToken`.
- Navigates to `/register?share_token=…&tenant_id=…`, `/login?next=…`,
  `/t/{tenantId}/share/pin?share_token=…&name=…`, `/t/{tenantId}/dashboard`,
  or `/verify-email`.
- Shows toast feedback on join failure.

## Verification
- Run: `cd frontend && bun test`
