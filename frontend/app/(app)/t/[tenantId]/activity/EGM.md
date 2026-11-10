# Activity

## Overview
The tenant activity feed at `/t/{tenantId}/activity`. It renders the shared
`ActivityFeed` component and puts a filter chip row on top of it, so an
admin can narrow the audit trail down to one kind of event (member change,
cash-out, event, and so on).

## Interface
- `ActivityPage` — default export; reads `tenantId` from the params promise
  and owns the `eventFilter` state.
- `FilterChip` — local button component; renders one filter chip with an
  `active` state.
- `FilterChipProps` — the chip's props: `label`, `active`, `onClick`.
- `eventFilter` — the selected event type; `undefined` means "all".
- `FILTERABLE_EVENTS` — imported from `@/components/activity/ActivityFeed`;
  the list of event types offered as chips.

## Invariants
- The filter is passed to the feed through the `eventFilter` prop, so the
  feed refetches whenever the selection changes.
- `undefined` is the "all" value; the "All events" chip is active exactly
  when no specific type is selected.
- The chip labels fall back to the raw event name when the translation key
  is missing.
- The page is read-only: it issues no mutations.

## Side Effects
- The `ActivityFeed` child fetches the tenant activity log over the network.
- Registers a `mousemove` free read-only view — no writes, no navigation.

## Verification
- Run: `cd frontend && bun test`
