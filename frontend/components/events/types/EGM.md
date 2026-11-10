# Events Types

## Overview
Domain type module for the events feature. It declares the request/response
shapes for the event calendar, its voting, its member roster, and the
event-to-expense conversion.

## Interface
- `EventCreate` — the create-event request body.
- `EventUpdate` — the update-event request body.
- `EventVoteResponse` — the result of casting a vote.
- `EventListResponse` — one event in a list (status, timing, vote counts).
- `EventDetailResponse` — a full event with its details.
- `EventMemberRosterItem` — one member in the event roster.
- `EventMemberRosterResponse` — the roster of an event.
- `EventSplitType` — the split mode used when an event is converted into an
  expense.
- `EventConvertRequest` — the body used to convert an event into an expense.
- `EventConvertResponse` — the result of that conversion.
- `index.ts` — re-exports the module's types.

## Invariants
- `EventListResponse.status` is one of the statuses the calendar styles:
  `open`, `voting_closed`, `converted`, `cancelled` (see `STATUS_CLASSES` in
  `../parts/day-panel-layout.ts`). A new status must be added there too.
- Event timestamps are ISO strings; the calendar converts them to *local* time
  (never through `toISOString()` for the minutes-of-day computation) to avoid
  UTC drift.
- `EventConvertRequest` mirrors the cash-out line-item contract, so a converted
  event produces an expense with the same shape a manual expense would have.
- The module is type-only — no runtime values.

## Side Effects
- None. Pure type declarations.

## Verification
- Run: `cd frontend && bun test`
