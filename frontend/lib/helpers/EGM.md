# Helpers (Cross-Feature Utilities)

## Overview

Small utilities used by more than one feature: the per-tenant share-token storage, the guest (PIN) session detectors, the VND money formatter re-export, and the navigation item configuration.

Everything here is deliberately framework-light — no React, no data fetching. A helper that only one feature uses belongs to that feature, not here.

## Interface

Share token (`share-token.ts`):

- `getShareToken(tenantId: string): string | null` — reads the tenant's share token.
- `setShareToken(tenantId: string, token: string): void` — stores the tenant's share token.
- `clearShareToken(tenantId: string): void` — removes the tenant's share token.
- `captureShareTokenFromUrl(tenantId: string, token?: string | null): string | null` — reads `?share_token=` and caches it.

Guest session (`ghost-session.ts`):

- `isGhostToken(token: string | null | undefined): boolean` — true when the JWT payload carries `ghost: true`.
- `hasGhostSession(): boolean` — true when the browser currently holds a PIN (guest) session.
- `getGhostSignInPath(): string | null` — where a guest should land when their session is unusable: `/t/<tenantId>/share`, or `null`.

Money (`format.ts`):

- `formatVnd` — re-export of `../api/format`; the source of truth stays in the API package, this module only gives plan imports a clean path.

Navigation (`nav-config.ts`):

- `NavItem` — `{ href: string; labelKey: string; icon: LucideIcon }`.
- `tenantNavItems(tenantId: string, t: (k: string) => string): NavItem[]` — dashboard, finance, community, calendar, settings.
- `globalNavItems(t: (k: string) => string): NavItem[]` — the user guide; not tenant-scoped.
- `allNavItems(tenantId: string | undefined, t: (k: string) => string): NavItem[]` — tenant items followed by global items.
- `BrandIcon` — re-export of the `Trophy` icon, reused in the mobile header.

## Invariants

- The share token is stored **per tenant**: localStorage key `cp:share:<tenantId>` and cookie `cp_share_<tenantId>`. A token must never leak from one tenant into another.
- The same share UUID gates the iCal feed and the share portal, so one admin rotation invalidates every public-by-URL surface for that tenant.
- `captureShareTokenFromUrl` must **not** strip the token from the URL — the token *is* the share link, and it must stay visible so re-navigation (back button, refresh, bookmark) keeps working without re-issuing the link.
- `captureShareTokenFromUrl` prefers the caller's already-parsed value (the app router's `useSearchParams`) and falls back to reading `window.location.search` only when no value is supplied.
- The share token is read from `localStorage` first (fast path) and the cookie second (private mode, quota exhaustion, SSR).
- `isGhostToken` returns `false` for a malformed token instead of throwing — an unreadable token is simply "not a guest session" as far as the UI is concerned.
- `isGhostToken` reads a claim only; it never validates the JWT signature. The backend is the sole authority on that.
- `getGhostSignInPath` returns `null` when the session is not a guest session or when the tenant is unknown — it must never fabricate a redirect target.
- A guest session is anchored to a tenant, not to a `users` row; guests must be routed back to the tenant's PIN page rather than to `/login`.
- `allNavItems` returns only the global items when `tenantId` is `undefined`, and tenant items first when it is present.
- The `labelKey` values are i18n keys, not translated strings; the `t` function is accepted for API compatibility and is not applied to `labelKey` here — translation happens at the render site.
- `formatVnd` keeps its source of truth in `lib/api/format.ts`; this module must not re-implement the formatting rules.

## Side Effects

- **Storage**: reads and writes `localStorage` key `cp:share:<tenantId>`.
- **Cookies**: writes, reads, and expires the `cp_share_<tenantId>` cookie (`path=/`, `max-age=31536000`, `SameSite=Lax`; `Max-Age=0` on clear). The `Secure` flag is omitted so `http://localhost` works in development.
- **URL**: reads `window.location.search` in `captureShareTokenFromUrl` when no token is passed. It never mutates the URL.
- **Storage read**: `hasGhostSession` reads `localStorage['accessToken']` to inspect the JWT payload.
- **DOM**: `getCookie`-style document access is limited to `document.cookie` reads and writes for the share token.
- No network calls, no timers, no module-level mutable state.

## Verification

- Run: `cd frontend && bun test`
