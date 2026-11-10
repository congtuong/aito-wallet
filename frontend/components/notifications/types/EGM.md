# Notification Types

## Overview
Domain type module for the notifications feature. It declares the shapes of the
notification payloads the server returns.

## Interface
- `NotificationAction` — one action carried by a notification (type, label, and
  the parameters the action handler needs).
- `NotificationMetadata` — the notification's metadata bag, including the
  optional `actions` array and the optional `batch_id` used by the settlement
  confirmation action.
- `NotificationResponse` — a notification record (id, tenant, title, body,
  read state, metadata, timestamps).
- `index.ts` — re-exports the module's types.

## Invariants
- A notification's action handlers are keyed by `NotificationMetadata.actions`;
  the renderer only offers actions when that array is present and non-empty.
- The settlement-confirmation action is only offered when
  `NotificationMetadata.batch_id` is a string.
- `NotificationMetadata` is optional on a notification — a plain informational
  notification carries no metadata, and every consumer must handle its absence.
- Read state is per notification, and the unread count is derived by the
  consumer, never stored separately.
- The module is type-only — no runtime values.

## Side Effects
- None. Pure type declarations.

## Verification
- Run: `cd frontend && bun test`
