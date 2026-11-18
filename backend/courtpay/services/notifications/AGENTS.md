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

## Tests

Outbox channel entries, dispatcher failure paths, worker sent/retry/
dead-letter, and one-shot action links: `backend/tests/test_notification_*.py`,
`test_action_tokens.py`.
