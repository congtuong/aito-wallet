# App Route Group

## Overview

The authenticated route group. Its layout is the application shell: it
guards unauthenticated visitors, loads the caller's tenant list, persists the
last visited tenant, and renders the desktop sidebar, the iOS-style mobile
nav bar, the mobile bottom tab bar, the quick-action overlay, the
notification popover, and the copilot surface.

The shell injects the tenant id into every tenant-scoped route, so pages
below this group read it from the URL rather than from a prop.

## Interface

- `AppLayout` — the default export; the group layout. It reads the tenant id
  out of the pathname with `/^\/t\/([^/]+)/` and wraps its children in
  `QuickActionProvider` and `CopilotSessionProvider`. Neither wraps
  `children` in the lazily loaded CopilotKit provider; doing so remounted the
  whole shell when the chunk arrived.
- `AppLayoutContent` — the shell body. Holds the tenant list, the auth
  guard, the tenant resolution, the collapse state, and the copilot
  visibility decision.
- `AppMobileHeader` (`components/parts/AppMobileHeader.tsx`) — the
  edge-to-edge mobile nav bar: group name, active tab label, notification
  bell, and one "more" menu (groups, profile, user guide, appearance,
  sign out).
- `MobileTabBar` (`components/parts/MobileTabBar.tsx`) — the five primary
  destinations from `tenantNavItems`, rendered as a flex row below the
  scroll area.
- `CopilotSidePanel` / `DynamicIslandCopilot` — lazily imported components
  (`ssr: false`) that mount their own `CopilotKitBoundary` only when the
  desktop panel opens or the tablet island is visible, so the roughly 80KB
  CopilotKit runtime is not part of the first paint.
- `AppMobileHeader` and `MobileTabBar` render only under `isCompact`; a
  CSS-hidden mobile tree would still mount its duplicate notification poller
  and menus on desktop.
- `AppError` — the group's error boundary. It catches errors inside the
  authenticated tree and offers a retry plus a way back to the dashboard.
- `AppLoading` — the group's loading boundary. It only fires inside the page
  subtree, because the layout's auth and tenant guards run first.
- `AppNotFound` — the group's 404, for `notFound()` thrown inside an
  authenticated route (a missing member id, a missing event id).
- Subdirectories:
  - [Components](./components/) — the app-shell components owned by this
    group, currently the email verification banner.
  - [Guide](./guide/) — the `/guide` product walkthrough page.
  - [Notifications](./notifications/) — the global `/notifications`
    centre across every tenant the caller belongs to.
  - [Profile](./profile/) — the `/profile` page for account details, bank
    configuration, and the webhook secret.
  - [Tenant Scope](./t/) — the `/t` routes: group creation plus the
    tenant-scoped pages. The emailed-code page lives in the `(auth)` group,
    not here.

## Invariants

- The auth guard waits for `hasCheckedSession` before deciding the reader is
  signed out. The session lives in `localStorage`, so during hydration React
  reuses the server state (no user); guarding on `!user` alone bounces a
  signed-in reader to the login page on every full page load.
- The tenant id is taken from the URL and only used when it matches a tenant
  in the fetched list. A tenant that is not in the list is never treated as
  the current tenant.
- A tenant-scoped route whose tenant cannot be resolved redirects to
  `/t/new` — the shell renders a blocking loader while the tenant metadata
  is still loading, so a slow load is not mistaken for a missing tenant.
- The tenant list is fetched once per session and refetched at most once for
  a tenant that is not in it. The `hasAttemptedFetch` ref guards against a
  fetch loop and is reset when the URL tenant changes.
- The copilot panel is shown only when the component is mounted, the
  pathname passes `shouldShowCopilotPanel`, and a valid tenant is loaded.
  All three conditions must hold.
- The nav items come from `allNavItems(tenantId, t)` in
  `lib/helpers/nav-config` — the single source of truth. The layout does not
  build its own list. The mobile tab bar renders `tenantNavItems` only.
- **The mobile shell is iOS-shaped.** The nav bar and tab bar are
  edge-to-edge and inset by `env(safe-area-inset-top)` /
  `env(safe-area-inset-bottom)`; `viewportFit: "cover"` in the root layout is
  what makes those insets resolve. The tab bar is a flex row, not `fixed`, so
  the `main` scroller ends above it. The mobile copilot FAB is lifted above
  the tab bar.
- Below `md`, the `.duo-canvas` drops its radius and shadow so the shell can
  be edge-to-edge; the rounded inset surface is a desktop treatment only.
- Appearance (locale/theme) lives in the mobile "more" menu, not in the nav
  bar. The nav bar keeps the group context on the left and at most two
  actions on the right.
- The layout renders nothing but a loader until it is mounted and the
  session has been checked.
- The tenant id is injected into the route tree through the URL, not through
  a prop. A page under this group reads it from `useParams` or `usePathname`.

## Side Effects

- Calls `tenantApi.list()` to load the caller's tenants, once on mount and
  at most once more for an unresolved tenant.
- Persists the last visited tenant id in storage through
  `useCurrentTenant`, which calls `saveLastTenantId` whenever the URL
  carries a tenant.
- Redirects with `router.push("/login")` for an unauthenticated reader and
  `router.push("/t/new")` for an unresolved tenant.
- Mounts the `EmailVerificationBanner`, which may issue a resend-code
  request.
- Lazy-loads the CopilotKit runtime chunks on demand.

## Verification

- Run: `cd frontend && bun test`
