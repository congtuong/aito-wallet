# Activity API Client

## Overview
Transport layer for the activity feed. One namespace object per domain, matching
the `lib/api/http` client conventions. It owns the query-string construction for
the tenant-scoped activity log endpoint and returns paginated data.

## Interface
- `ActivityListParams` — optional query parameters: `page`, `page_size`, `event`,
  `actor`, `from`, `to`.
- `activityApi` — the client namespace.
  - `activityApi.list(tenantId, params?, page_size?)` — fetches a page of
    activity log entries; returns `PaginatedData<ActivityLogResponse>`.
- `index.ts` — re-exports `activityApi` (`export { activityApi }`).

## Invariants
- `tenantId` is the first argument of every method; the client never infers the
  tenant from a global.
- `params` accepts either a full parameter object or a bare page number; the
  numeric form is the legacy shape and still sets `page` and `page_size`.
- `page` defaults to `1` and `page_size` defaults to `20` when omitted.
- Empty/undefined optional filters (`event`, `actor`, `from`, `to`) are omitted
  from the query string rather than sent as empty values.
- The client returns parsed JSON; it never throws a bespoke error type — HTTP
  failures surface as `ApiError` from `lib/api/http`.

## Side Effects
- Issues an HTTP `GET` to `/api/activity/{tenantId}` through the shared
  `request` helper, which attaches the bearer token and refreshes the session on
  a 401.
- No local storage writes; no cache of its own.

## Verification
- Run: `cd frontend && bun test`
