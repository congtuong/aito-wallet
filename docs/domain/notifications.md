# Notifications

Outbox-based delivery to in-app, Telegram and email, plus the signed action
links carried by email/Telegram.

## Pipeline

1. A domain service calls `NotificationOutbox.enqueue` **in its own
   transaction**. The row is written immediately; `in_app` is always present.
2. Telegram/email entries are added only when the member enabled the channel
   and the transport can reach them (private Telegram link + bot token;
   account email + SMTP enabled). Ghosts get exactly one entry.
3. The ARQ cron `process_notification_outbox` (every 5s) claims due channels
   with `FOR UPDATE SKIP LOCKED`, re-checks preferences, claims each channel
   with a lease, sends, and records the outcome. **Queueing is not delivery.**

## Reading delivery state

- channel key absent → never queued (preference/address/SMTP disabled);
- `pending` + `attempts: 0` → not attempted yet (worker down, backlog, wrong
  DB) — not proof of failure;
- `sending` + live lease → claimed and in flight;
- `failed` / `dead_letter` → read `last_error`; it can come from preparation
  (no email/link) as well as the transport;
- `skipped` → the user disabled the channel after the row was written.

The producer may report per-channel counts (`notified`, `in_app`, `telegram`,
`email`); those are counts of **queued** entries.

## Links and actions

- `notif_metadata.links` carries `app` (staff) and `share` (portal) paths.
  Producers never hand-build URLs.
- Actionable types carry `notif_metadata.actions` for the in-app renderer and
  mint `/act/<token>` links for email/Telegram via the action-token system.
- Tokens: HMAC over the row, never stored; TTL 30 days; one use; a changed
  target digest refuses as `action_superseded`; using one revokes the member's
  other links on that target.
- Every decision — link or authenticated app path — settles the sender's
  notification through `store.settle_for_member`: it is marked read and its
  `notif_metadata.actions` are dropped, so the inbox cannot offer a decision
  that was already taken. A terminal target also drops the buttons for every
  recipient (`revoke_for_target`), without marking their messages read.
- The list endpoints re-filter `notif_metadata.actions` against still-live
  token rows (`store.visible_metadata`), so legacy rows or a superseded round
  never render a dead button. Every returned action URL carries
  `?notification_id=<id>`.
- An in-app press claims `store.guard_notification_action` after the target
  lock: the notification row is locked, `notif_metadata.action_taken` is
  written, and any second press of that card — same or opposite button — is
  refused with 409. The marker outlives the 30-day token cleanup. Calls
  without `notification_id` (the cash-out, settlement and events pages) are
  deliberate edits and stay allowed.
- Event targets (`event_created`/`event_reminder`, `join`/`decline`) mint only
  while `event_status == "open"` and only for account holders. Event digest =
  title, status, start, end, location.
- The public confirmation page is `frontend/app/act/[token]`; every action id
  needs a label there (`join` → "Tham gia", `decline` → "Từ chối").

## Email and Telegram copy

- Payment blocks (amount, bank, QR) appear only when the producer put money in
  metadata; an event mail has none.
- Event CTA follows status (RSVP vs. view detail) and the notes state the
  message is an invitation, not a payment request.
- Email/Telegram decision buttons come from `ACTION_SPECS`, with the
  descriptions shown before the click.

## Where the code lives

`backend/courtpay/services/notifications/` (`outbox.py`, `worker.py`,
`dispatchers.py`, `preferences.py`, `actions/`), config in
`backend/courtpay/config.py`, frontend renderers in
`frontend/components/notifications/`. Environment: `EMAIL_ENABLED`, `SMTP_*`,
`TELEGRAM_BOT_TOKEN`, `ACTION_TOKEN_SECRET`, `FRONTEND_URL`.
