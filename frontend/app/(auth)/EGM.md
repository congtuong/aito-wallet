# Auth Route Group

## Overview
The authentication route group. It renders the sign-in, registration, and
password-recovery flows on a centered card layout with CourtPay branding,
deliberately free of the sidebar and navigation chrome the authenticated
shell carries.

The group owns no providers of its own — it relies on the root layout's
`AppProviders`.

## Interface
- `AuthLayout` — the default export; the group layout. It renders the
  CourtPay logo linking to `/`, the `PreferenceDock` in the top-right
  corner, and the card container the auth pages render into.
- Subdirectories:
  - [Login](./login/EGM.md) — the `/login` credential form, the `next` redirect
    handling, and the Google entry point.
  - [Register](./register/EGM.md) — the `/register` two-step wizard, including
    the share-flow branch that joins a group on signup.
  - [Forgot Password](./forgot-password/EGM.md) — the `/forgot-password` reset
    request form.
  - [Reset Password](./reset-password/EGM.md) — the `/reset-password` page that
    consumes the reset token.

## Invariants
- The layout never renders the app shell. Auth pages are intentionally free
  of the sidebar, the notification popover, and the copilot surface.
- The layout does not declare a provider. `AuthProvider`, `ThemeProvider`,
  and `LocaleProvider` live in the root layout's `AppProviders`, and
  re-declaring them here would fork the session state.
- `PreferenceDock` is pinned to the top-right corner so the locale and theme
  controls are reachable on every auth screen.
- The logo link points at `/`, the landing route.
- The card container constrains the content to `max-w-md`; the pages inside
  it own their own padding and spacing.

## Side Effects
- The pages in this group perform the authentication network calls and the
  session writes. The layout itself issues none.
- `PreferenceDock` reads and writes the locale and the theme.

## Verification
- Run: `cd frontend && bun test`
