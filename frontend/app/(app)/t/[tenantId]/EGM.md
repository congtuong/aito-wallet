# Tenant Root

## Overview
The tenant entry route at `/t/{tenantId}`. It exists so the bare tenant URL
lands on the dashboard instead of a 404, and it keeps the old bookmark shape
working.

## Interface
- `TenantRootPage` — default export; an async Server Component that awaits
  the params promise and redirects.
- Subdirectories:
  - [Dashboard](./dashboard/EGM.md) — the tenant landing page: position,
    quick actions, month summary, charts, and recent cash-outs.
  - [Finance](./finance/EGM.md) — the tabbed finance hub for expenses,
    payments, transfers, recurring items, and settlement.
  - [Members](./members/EGM.md) — the member directory with balances, search,
    and the settlement flow.
  - [Settings](./settings/EGM.md) — group metadata, AI provider, Telegram
    integration, and the danger zone.
  - [Calendar](./calendar/EGM.md) — the unified month-grid events surface.
  - [Activity](./activity/EGM.md) — the filtered tenant audit feed.
  - [Chat](./chat/EGM.md) — the full-page copilot workspace.
  - [Telegram Link](./telegram-link/EGM.md) — the post-registration Telegram
    binding step.
  - [Events](./events/EGM.md) — the retired events hub, kept as a redirect to
    the calendar.

## Invariants
- The redirect target is derived from the same `tenantId` the route was
  opened with — the page never invents a tenant.
- The route renders no UI and issues no network calls of its own.

## Side Effects
- Issues a server-side `redirect()` to `/t/{tenantId}/dashboard`.

## Verification
- Run: `cd frontend && bun test`
