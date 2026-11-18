# Notification Action Handlers

## Overview
The concrete action handlers behind the notification action renderer. Each
handler is a React component that renders the action UI for one notification
type, and the module's registry wires those handlers into the
`NotificationActionFactory`.

## Interface
- `TransferApprovalAction` — the approve / reject surface for a pending bank
  transfer.
- `SettlementConfirmAction` — the confirm surface for an open settlement batch.
- `EventRsvpAction` — the one-tap join / decline surface for event
  notifications; the producer supplies the authenticated vote endpoints only
  for members with an account.
- `notificationActionFactory` — the singleton registry instance.
- `index.ts` — re-exports `TransferApprovalAction`, `SettlementConfirmAction`,
  `EventRsvpAction`, and `notificationActionFactory`.

Registry entries:
- `transfer_approval` → `TransferApprovalAction`, rendered only when the
  notification's `notif_metadata.actions` is a non-empty array.
- `settlement_created` → `SettlementConfirmAction`, rendered only when
  `notif_metadata.batch_id` is a string.
- `event_created` / `event_reminder` → `EventRsvpAction`, rendered only when
  `notif_metadata.actions` is a non-empty array (ghosts get the link only).

## Invariants
- A handler declares a `type`, a `component`, a `shouldRender` predicate, and
  optionally an `animationConfig` — the contract in `../types.ts`.
- `shouldRender` is a pure predicate over the notification; it must not fetch
  data or mutate anything.
- The registry is keyed by type and `register` overwrites an existing entry for
  the same type — a type may only be registered once.
- A handler component receives `notification`, `onActionComplete`, and the
  optional `compact` flag, and must call `onActionComplete(notificationId)`
  after a successful action so the notification can be marked as handled. A
  branch that takes no action — for example the settlement handler when the
  batch is already paid — reports nothing.
- A handler renders nothing (or an inert state) when its own prerequisites are
  missing — for example the settlement handler when the batch is already paid.
- The handlers are where a notification action is normally performed; the
  renderer's legacy fallback path is the one exception, and it only calls the
  generic notification action endpoint.

## Side Effects
- `TransferApprovalAction` resolves the approve/reject action from the
  notification's `notif_metadata.actions` and posts it through the generic
  notification action endpoint (`notificationApi.callAction`) with the method,
  URL and payload the notification carries.
- `SettlementConfirmAction` calls the settlement confirm endpoint.
- `EventRsvpAction` posts the `join` action (`vote_kind=yes`) or the
  `decline` action (`vote_kind=no`, not a retraction) through
  `notificationApi.callAction`, using the URLs carried in
  `notif_metadata.actions`.
- All three surface failures through the `sonner` toast; the transfer and
  settlement handlers animate their state transitions with GSAP.
- `notificationActionFactory` holds registry state in memory only — nothing is
  persisted.

## Verification
- Run: `cd frontend && bun test`
