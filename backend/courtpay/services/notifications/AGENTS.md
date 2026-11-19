# Notifications — binding rules

These are runtime contracts, not style notes. Domain rules live in
`docs/domain/notifications.md`.

- **Enqueue only.** Domain code writes through `NotificationOutbox.enqueue()`
  in its own transaction; never insert a `Notification` row directly.
- **`prepare()` is serial.** It may query the database and runs one row at a
  time — one `AsyncSession` must not be used concurrently.
- **`deliver()` touches no database.** The worker runs channel deliveries in
  parallel, so a query here races the shared session.
- **Claim before send.** A channel is flipped to `sending` with a committed
  `claim_id` + `lease_expires_at`; never dispatch a channel whose lease is
  live. A crashed worker is retried only after expiry.
- **Finish through `outbox.finalize()`.** It re-reads the row under
  `FOR UPDATE` and merges only the channel whose claim matches; a whole-map
  write from memory resets another worker's claim and re-sends.
- Dispatchers raise on failure; the worker records `pending`/`failed` and owns
  the backoff/dead-letter schedule.
- Never put a token in `notif_metadata` — the read API returns it verbatim.
  Tokens are minted into `notification_action_tokens`.
- **Settle on every decision.** After a link or an in-app decision, call
  `store.settle_for_member` in the same transaction: the recipient's
  notification is read, its `actions` are dropped and `action_taken` is
  stamped. A terminal target calls `revoke_for_target`, which drops buttons
  for every recipient. The list endpoints filter `actions` against live token
  rows and tag each URL with `notification_id`.
- **A card decides once.** In-app decision routes accept `notification_id`
  and their service calls `store.guard_notification_action` after the target
  lock. It locks the notification row, refuses a card whose `action_taken` is
  set (or whose links are all spent), and stamps the claim. Requests without
  `notification_id` come from the domain pages and remain deliberate edits.

## Tests

Outbox channel entries, dispatcher failure paths, worker sent/retry/
dead-letter, one-shot action links, and inbox settle state:
`backend/tests/test_notification_*.py`, `test_action_tokens.py`,
`test_notification_action_state.py`.
