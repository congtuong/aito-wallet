# App Router Root

## Overview
The root of the Next.js App Router tree of CourtPay. This directory holds the
root layout, the root page, the root route boundaries (loading, error,
not-found), and the global stylesheet; everything below it is organised into
route groups.

Route groups carry the access model in their names: `(app)` is the
authenticated shell, `(auth)` is the credential flows, and `(public)` is the
token-scoped guest portal. The parentheses do not appear in the URL, so the
same path can exist in more than one group.

## Interface
- `RootLayout` — the root layout. A Server Component that binds the Outfit
  font via `next/font/google`, declares `lang="vi"`, renders the shared
  luminous background, wraps the tree in `AppProviders`, and mounts the
  Sonner toaster. It also emits the skip link to `#main`.
- `metadata` — the exported Next.js metadata: title and description.
- `HomePage` — the `/` page. A Client Component that reads `useAuth()` and
  renders `LandingView` with the current user and the logout handler, behind
  a spinner while the auth state settles.
- `RootError` — the root error boundary. It catches unhandled errors in the
  segments below the root layout; errors in the root layout itself need
  `app/global-error.tsx`. It re-renders the segment through `retry`.
- `RootLoading` — the root loading boundary. Next.js wraps the page in a
  `<Suspense>` and this is what shows while a segment streams in.
- `RootNotFound` — the root 404. Since Next.js 13.3 it handles every URL that
  matches no route, as well as any `notFound()` thrown below the root.
- `globals.css` — the TailwindCSS 4 entry point. It imports `tailwindcss`,
  `tw-animate-css`, and the shadcn theme, then declares the oklch light/dark
  tokens, the luminous background variables, and the animation utilities.
  Tailwind 4 syntax is in use — the legacy `tailwind.config.js` pattern does
  not apply.
- Subdirectories:
  - [API Routes](./api/EGM.md) — the App Router route handlers, currently the
    CopilotKit runtime bridge.
  - [App Route Group](./(app)/EGM.md) — the authenticated shell and the
    tenant-scoped pages.
  - [Auth Route Group](./(auth)/EGM.md) — login, registration, and the
    password-reset flows.
  - [Public Route Group](./(public)/EGM.md) — the guest share portal.
  - [OAuth Callback](./oauth-callback/EGM.md) — the bridge page that persists
    the session after a Google OAuth redirect.

## Invariants
- The skip link and the `<main id="main">` anchor are the accessibility
  contract between the root layout and the route groups.
- `suppressHydrationWarning` on `<html>` absorbs the theme attribute
  difference between the server and the client.
- The background orbs are static. Animated pulse plus heavy blur made the
  GPU compositor repaint every tick; the static gradient looks the same and
  costs zero paint time.
- The root layout owns the providers. Route groups must not re-declare
  `AuthProvider`, `ThemeProvider`, or `LocaleProvider`.
- Route groups encode the access model. A page under `(public)` must never
  import from `AuthProvider`; a page under `(app)` must never assume a
  session exists before the shell guard has run.
- Tenant-scoped routes take the tenant id from the URL. It is never passed
  through a query string or read from a client-side store when the URL
  carries it.
- The shared share token is the authorization primitive for the guest
  portal. It travels by URL and is mirrored per tenant by
  `lib/helpers/share-token.ts` into `localStorage` (`cp:share:<tenantId>`)
  and a `cp_share_<tenantId>` cookie. It is never logged and never crosses
  tenants.
- Copy is localized through `useLocale()`. Raw user-facing English strings
  are not added to page components.
- Motion is opt-out. Entrances and staggers run through
  `whenMotionAllowed`, and the durations and easings come from the tokens in
  `lib/motion/tokens`.

## Side Effects
- Reads the session from `localStorage` and the share token from the cookie
  mirror through the shared context and API helpers.
- Every tenant-scoped page calls the backend over the network through the
  API client package `lib/api/` (barrel `lib/api/index.ts`).
- The app writes to the browser clipboard on the dashboard's share action.
- The CopilotKit route handler makes outbound calls to the Agno agent
  backend.

## Verification
- Run: `cd frontend && bun test`
