# Events (Redirect)

## Overview
The retired events hub at `/t/{tenantId}/events`. Events were consolidated
into the unified calendar, so this route survives only as a
bookmark-friendly redirect. It holds no feature code.

## Interface
- `EventsRedirectPage` — default export; an async Server Component that awaits
  its params and redirects to `/t/{tenantId}/calendar`.

## Invariants
- The redirect target is the tenant-scoped calendar `/t/{tenantId}/calendar`;
  the tenant id comes from the route's own params promise, not from the
  surrounding `(app)` layout, which resolves a tenant only from a `/t/{id}`
  prefix.
- The route never renders UI. Any inbound link to the old events URL lands
  on that tenant's calendar instead of a 404.

## Side Effects
- Issues a server-side `redirect()` to `/t/{tenantId}/calendar`.
- Performs no network calls and holds no client state.

## Verification
- Run: `cd frontend && bun test`
