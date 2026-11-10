# Notification Parts

## Overview
The presentational pieces of the notification dropdown: the bell trigger, the
dropdown header, the notification list, and the "view all" link.

## Interface
- `NotificationBellButton` — the trigger that opens the dropdown and shows the
  unread badge.
- `NotificationDropdownHeader` — the dropdown's header row.
- `NotificationList` — the scrollable list of notifications.
- `NotificationViewAllLink` — the link to the full notification page.

## Invariants
- The unread count is derived by the parent and passed down; the parts do not
  fetch the notifications themselves.
- A notification that has been read is rendered in its read state — the unread
  marker is never stored separately from the notification's own read flag.
- `NotificationBellButton` exposes the unread count as an accessible label, not
  only as a visual badge.
- `NotificationViewAllLink` navigates with `next/link`; it is not a button that
  triggers a router call.
- The parts are presentational and fully controlled.

## Side Effects
- None. The bell button toggles the dropdown through the dropdown primitive;
  the list and header are pure renderers.

## Verification
- Run: `cd frontend && bun test`
