# Dashboard

## Overview
The tenant dashboard at `/t/{tenantId}/dashboard`. It is the landing page
of every group: the group identity header, the caller's own position, the
quick actions, the month summary, the charts, the action queue, and the
recent cash-out list. It also carries the "share this group" button that
produces the public invite link.

## Interface
- `DashboardPage` — default export; reads `tenantId` from the params promise
  and owns the reveal animation.
- `containerRef` — ref to the page root, used to scope the GSAP animation.
- `currentMember` — the caller's row in this tenant, resolved with
  `findCurrentTenantMember(members, user?.id)`.
- `isAdmin` — true when the caller's role is `admin` or `owner`; gates the
  admin-only quick actions.
- `myRemainingAmount` / `myCredit` / `myNetPosition` — the caller's
  position. `myNetPosition = credit - remaining_debt`, so a positive value
  means others owe the caller.
- `DashboardCharts` — lazily imported child (`@/components/dashboard/DashboardCharts`).

## Invariants
- `tenantId` comes from the route params and is passed to every tenant-scoped
  child.
- The dashboard waits for `useTenantDashboardData` to finish before
  rendering; the loading spinner is the only thing shown while it is in
  flight, so no section renders with partial data.
- `isAdmin` is derived from the member role, never from the URL or from a
  client-side flag.
- The net position is computed as credit minus remaining debt. A member with
  no row in the tenant resolves to zero for both values.
- The pending-settlement count handed to the action queue is `1` when the
  caller's pending amount is above zero, and `0` otherwise.
- Recharts is loaded on demand with `ssr: false` — it is roughly 150KB
  min+gzip plus d3 and lives below the fold.
- The share link is built from the current origin, so it always points at
  the deployed host.

## Side Effects
- `useTenantDashboardData(tenantId)` fetches the tenant, members, cash-outs,
  transfers, report summary, debt summary, and upcoming recurring expenses.
- Calls `shareTokenApi.get(tenantId)` and writes the invite URL to the
  clipboard via `navigator.clipboard.writeText`.
- Shows toasts for the share-copied, share-missing, and share-failed paths.
- Runs a GSAP reveal animation for the sections.

## Verification
- Run: `cd frontend && bun test`
