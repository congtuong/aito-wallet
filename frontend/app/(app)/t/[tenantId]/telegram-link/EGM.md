# Telegram Link

## Overview
The post-registration onboarding page at `/t/{tenantId}/telegram-link`. It
wraps the shared `LinkTelegramStep` component — deep link plus polling — and
exposes a single "Open dashboard" CTA so a member who does not want to link
Telegram can skip past it.

Both the share-flow registration and the direct group creation route the new
member here first.

## Interface
- `TelegramLinkPage` — default export; wraps `TelegramLinkInner` in a
  `Suspense` boundary with a spinner fallback.
- `TelegramLinkInner` — the page body; reads `tenantId` from `useParams`.
- `goDashboard()` — navigates to `/t/{tenantId}/dashboard`; wired to both
  the link-success and the skip callbacks.

## Invariants
- `tenantId` comes from the route params and is passed to
  `LinkTelegramStep` — the Telegram binding is per tenant.
- Linking is optional. Skipping and succeeding both land on the same
  dashboard route.
- The page is reached with a valid session; it does not perform its own
  authentication.

## Side Effects
- The `LinkTelegramStep` child opens a Telegram deep link and polls the
  backend for the binding status.
- Navigates to `/t/{tenantId}/dashboard` on success or skip.

## Verification
- Run: `cd frontend && bun test`
