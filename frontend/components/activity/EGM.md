# Activity

## Overview
The tenant audit feed. It renders a vertical list of activity-log entries and
extends it incrementally with a load-more button, so an admin can scan what
happened in the group (member archiving, share-token rotation, …) without a
virtualised scroller.

## Interface
- `ActivityFeed` — the feed component; props `tenantId`, optional
  `eventFilter` (dot-notation event name, e.g. `pin.changed`), optional
  `pageSize` (defaults to `20`).
- `ActivityEntry` — one feed entry; props `{ entry: ActivityLogResponse }`.
- `EVENT_LABELS` — the map of known event names to their human labels
  (`share_token.rotated`, `member.archived`, `member.restored`).
- `FILTERABLE_EVENTS` — the list of event names that can be used as a filter,
  derived from the keys of `EVENT_LABELS`.
- Subdirectory: [API Client](./api/EGM.md) — the `activityApi` transport.

## Invariants
- The feed re-fetches from page 1 whenever `tenantId`, `eventFilter`, or
  `pageSize` changes — a filter change must not keep the previous page's
  cursor.
- A module-scoped request id guards against out-of-order responses: a stale
  response can never overwrite the latest result.
- The loading flag is set inside a microtask rather than synchronously in the
  effect, so React does not observe a cascading render; the microtask still
  runs before the network resolves, so the spinner always appears on a filter
  change.
- An event name without an entry in `EVENT_LABELS` falls back to the raw event
  name — the feed must never render an empty label.
- The changes summary shows at most two entries of the entry's `changes` map.
- The entry's timestamp is formatted with the app locale; the locale is passed
  into the formatter because the helper runs outside React and cannot read the
  app locale itself.
- Load-more extends the current page instead of replacing the list.

## Side Effects
- Fetches the activity log through `activityApi.list` on mount and on every
  filter / page change.
- No local storage writes.

## Verification
- Run: `cd frontend && bun test`
