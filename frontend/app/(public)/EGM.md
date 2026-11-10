# Public Route Group

## Overview
The unauthenticated guest portal — the read-mostly, token-scoped view a
non-member gets from an invite link. The layout is intentionally minimal: no
sidebar, no copilot surface, no authenticated-only chrome.

The share landing page does read the auth context to detect whether the
visitor already has an account, but it never requires one: `user` is `null`
for a guest and the page stays fully functional. The group must not depend
on a session for authorization — the share token is what authorizes the
visitor.

## Interface
- `PublicLayout` — the default export; the group layout. It wraps the
  children in `<main id="main">` and renders the `LocaleToggle` and
  `ThemeToggle` in a fixed top-right dock.
- `PublicError` — the group's error boundary. It catches errors inside the
  share portal and asks the visitor to request a fresh share link rather
  than leaving them trapped in a broken view.
- `PublicLoading` — the group's loading boundary, shown while a share page
  streams in.
- `PublicNotFound` — the group's 404. It means "share link expired" — an
  expired or revoked token. It links to `/login` rather than bouncing the
  visitor to the login form mid-flow.
- Subdirectories:
  - [Public Tenant Routes](./t/EGM.md) — the `/t/{tenantId}` public routes:
    the share landing page and the PIN sign-in beneath it.

## Invariants
- The group must not render the authenticated shell. The `<main id="main">`
  wrapper is the page's only landmark, and it matches the skip-link target
  the root layout emits.
- The share token is the authorization primitive. It travels by URL and is
  mirrored per tenant by `lib/helpers/share-token.ts` into `localStorage`
  (`cp:share:<tenantId>`) and a `cp_share_<tenantId>` cookie. It is never
  logged and never crosses tenants.
- Token lifecycle belongs to the share-token helpers in
  `lib/helpers/share-token.ts` (`getShareToken`, `setShareToken`,
  `clearShareToken`, `captureShareTokenFromUrl`) and the `shareTokenApi`
  client re-exported from `lib/api/`. The authenticated `tenantApi.*`
  helpers must not be used to authorize a share view.
- The layout does not declare a provider. It relies on the root layout's
  `AppProviders` for locale and theme.
- The 404 is a share-specific state, not a generic "not found" — a visitor
  whose link expired needs the admin to send a new one.

## Side Effects
- `LocaleToggle` and `ThemeToggle` read and write the locale and the theme.
- The pages in this group perform the token-scoped network calls and the
  share-token storage writes.

## Verification
- Run: `cd frontend && bun test`
