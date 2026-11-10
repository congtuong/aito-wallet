# Global Notifications

## Overview
The cross-tenant notification centre at `/notifications`. Unlike the
tenant-scoped notification page, it lists notifications from every group the
caller belongs to, with the tenant name on each row and a link straight into
that tenant's dashboard.

## Interface
- `GlobalNotificationsPage` — default export; owns the selected-notification
  state and the entrance animation.
- `containerRef` — ref to the page root, used to scope the GSAP animation.
- `selectedId` — the id of the notification shown in the detail slide-over.
- `NotificationFilter` — the filter type imported from
  `@/lib/hooks/use-notifications`.
- `notificationActionFactory` — the action factory imported from
  `@/components/notifications/handlers`, handed to the action renderer.

## Invariants
- The list state comes from `useNotifications(t)` — the page owns the filter
  and the pagination indirectly through the hook, not through its own fetch.
- The read filter offers exactly two values: `all` and `unread`.
- The entrance animation runs once, after the first non-empty load, and is
  skipped when the reader asked for reduced motion.
- Marking a notification read also refreshes the row state; the action
  renderer's completion callback marks the notification read so a completed
  action never leaves an unread badge.
- The detail slide-over resolves the selected notification from the loaded
  items. A notification that is no longer in the list renders nothing.
- The "mark all read" button is disabled when the list is empty.

## Side Effects
- `useNotifications` fetches the notifications over the network.
- Marks notifications read, individually and in bulk, through the hook.
- Runs notification action handlers through `NotificationActionRenderer`.
- Runs a GSAP entrance animation for the notification cards.

## Verification
- Run: `cd frontend && bun test`
