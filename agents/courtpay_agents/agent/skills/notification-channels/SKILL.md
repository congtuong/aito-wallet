---
name: notification-channels
description: "Reference: how CourtPay notifications reach members (in-app, Telegram, email), what the event RSVP action links do, and how to diagnose a missing message. Developer/agent reference — not a routed module."
allowed-tools: []
---

# Notification Channels (reference)

This is a reference for people and agents reading the codebase. It is **not**
wired into the keyword router: notifications are read through the generic
read-only surface (`list_notifications`), and nothing here overrides a member's
read state on their behalf.

## Pipeline

1. A domain service calls `NotificationOutbox.enqueue` inside its own
   transaction. The row is written immediately; `in_app` is always present.
2. Telegram/email entries are added only when the user enabled that channel
   **and** the transport can reach them (private Telegram link + bot token;
   account email + SMTP enabled). A ghost (no account) therefore has exactly
   one entry.
3. An ARQ cron (`process_notification_outbox`, every 5s) claims due channels,
   re-checks preferences, sends, and records the outcome in
   `notifications.delivery_status`. Queueing is not delivery.

## Reading a delivery state

- channel key absent → never queued (preference, address or SMTP disabled);
- `pending` + `attempts: 0` → not attempted yet (worker down, backlog, wrong
  database) — not proof of failure;
- `sending` + live lease → claimed and in flight;
- `failed` / `dead_letter` → read `last_error`; it can come from preparation
  (no email address, no Telegram link) as well as the transport;
- `skipped` → the user turned the channel off after the row was written.

## Event RSVP actions

`event_created` / `event_reminder` notifications can carry `join` / `decline`
actions. In-app buttons use the authenticated vote endpoints; email and
Telegram buttons use signed `/act/<token>` links (30 days, one use, refused as
`action_superseded` when the event changed). A ghost or a closed event mints
no links. See `docs/features/event-notifications.md` for the user-facing rules.

## MCP surface

The MCP server exposes `list_notifications(unread_only, type)`,
`mark_notification_read(notification_id)` and `mark_all_notifications_read()`
for the member's own inbox. Read-state changes are the member's action — an
agent must not bulk-mark notices as read unless the user explicitly asks.

## Constraints worth remembering

- Never tell a member "email sent" based on a queued row; check
  `delivery_status` and the worker.
- Notifications about events are invitations, not payment demands; money
  blocks (amount, bank, QR) only appear when the producer put money in the
  metadata.
- Deep links live in `notif_metadata.links` (`app` for staff, `share` for the
  portal); do not hand-build paths.
