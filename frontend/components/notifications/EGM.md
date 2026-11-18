# Notifications

## Overview
The notification feature. It renders a notification's detail view, dispatches a
notification to the action handler that can act on it, and owns the registry
that maps a notification type to its handler.

## Interface
- `NotificationDetail` — the full detail view; props `notification`,
  `isUpdating`, `onMarkRead`, `onActionComplete`, `onClose`.
- `NotificationActionRenderer` — picks the handler for a notification and
  renders it; props `notification`, `onActionComplete`, `factory`, optional
  `compact`.
- `NotificationActionRendererProps` — the props contract.
- `NotificationActionFactory` — the registry class: `register(handler)`,
  `get(type)`, `has(type)`, `types()`.
- `NotificationActionProps` — the props every action handler component
  receives: `notification`, `onActionComplete`, optional `compact`.
- `NotificationActionHandler` — the handler descriptor: `type`, `component`,
  `shouldRender`, optional `animationConfig`.
- `AnimationConfig` — the animation descriptor of a handler.
- Subdirectories:
  - [Handlers](./handlers/EGM.md) — the transfer-approval, settlement-confirm,
    cash-out approval, and event-RSVP handlers and the registry instance.
  - [Handler Parts](./handlers/parts/EGM.md) — the presentational pieces of the
    handlers.
  - [Parts](./parts/EGM.md) — the bell button, dropdown header, list,
    "view all" link, and the closed-bill settlement card (amount, bank
    details, QR, transfer content, payment link).
  - [Types](./types/EGM.md) — the notification shapes.

## Invariants
- A notification is rendered by the handler registered for its `type` only when
  that handler's `shouldRender` predicate accepts it.
- When no handler applies, the renderer falls back to the legacy action buttons
  built from `notif_metadata.actions`; when there are no actions either, it
  renders nothing.
- The registry is keyed by type; `register` overwrites an existing entry, so a
  type must only be registered once.
- An action handler reports completion through `onActionComplete(notificationId)`
  — the handler never marks the notification as read itself.
- The read state is the notification's own `is_read` flag. `NotificationDetail`
  shows the unread badge and the "mark read" action only while it is false, and
  it mounts the action renderer only in that same window — the renderer itself
  renders neither.
- The renderer dispatches to a registered handler and performs no request of its
  own on that path. Its legacy fallback — rendered when no handler is
  registered — does issue the generic notification action call
  (`notificationApi.callAction`) for the action URLs carried in
  `notif_metadata.actions`.

## Side Effects
- The legacy fallback action buttons call the notification action API and
  surface failures through the `sonner` toast.
- The renderer animates the action row with GSAP under `whenMotionAllowed`.
- No storage writes.

## Verification
- Run: `cd frontend && bun test`
