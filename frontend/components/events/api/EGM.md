# Events API Client

## Overview
Transport layer for the events feature. It exposes two namespaces — one for the
event CRUD/voting endpoints and one for the tenant's public share token — using
the shared `lib/api/http` client.

## Interface
- `eventApi` — the event client namespace:
  - `eventApi.list(tenantId, ...)` — lists events for a tenant.
  - `eventApi.create(tenantId, data: EventCreate)` — creates an event; returns
    `EventDetailResponse`.
  - `eventApi.get(tenantId, id)` — fetches one event; returns
    `EventDetailResponse`.
  - `eventApi.update(tenantId, id, data: EventUpdate)` — updates an event;
    returns `EventDetailResponse`.
  - `eventApi.delete(tenantId, id)` — deletes an event.
  - `eventApi.closeVoting(tenantId, id)` — closes voting; returns
    `EventDetailResponse`.
  - `eventApi.vote(tenantId, id, ...)` — casts a vote.
  - `eventApi.unvote(tenantId, id)` — removes a vote.
  - `eventApi.listMembers(tenantId, eventId)` — fetches the event roster;
    returns `EventMemberRosterResponse`.
  - `eventApi.notify(tenantId, id)` — re-sends the event reminder to the rest
    of the tenant; returns `EventNotifyResponse` (`{ notified: number }`).
  - `eventApi.setMemberVote(tenantId, id, memberId, voteKind)` — host/admin
    records an RSVP for a member who has not answered.
  - `eventApi.convert(tenantId, id, data: EventConvertRequest)` — converts an
    event into an expense; returns `EventConvertResponse`.
- `shareTokenApi` — the share-token client namespace:
  - `shareTokenApi.get(tenantId)` — returns `{ share_token: string | null }`.
  - `shareTokenApi.rotate(tenantId)` — rotates the token; returns
    `{ share_token: string }`.
- `index.ts` — re-exports `eventApi` and `shareTokenApi`.

## Invariants
- `tenantId` is the first argument of every method; the client never infers the
  tenant from a global.
- Mutating methods that act on an existing event (`update`, `delete`,
  `closeVoting`, `vote`, `unvote`, `convert`) target a specific event id within
  the tenant path. `create` POSTs to the collection endpoint
  `/api/tenants/{tenantId}/events`.
- `convert` is the only path that turns an event into an expense; no other
  client method creates a cash-out from an event.
- The client returns parsed JSON and raises `ApiError` on HTTP failures; it
  does not swallow errors or retry.

## Side Effects
- Issues HTTP requests through the shared `request` helper, which attaches the
  bearer token and refreshes the session on a 401.
- `shareTokenApi.rotate` changes a tenant-scoped secret server-side.
- No local storage writes.

## Verification
- Run: `cd frontend && bun test`
