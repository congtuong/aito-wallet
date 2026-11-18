# courtpay/services/notifications

> Domain rules: `docs/domain/notifications.md`. This file owns this package's
> symbols and local traps only.

## Overview

The outbox-based notification subsystem. Domain code calls
`NotificationOutbox.enqueue` inside the same transaction as the business
event that triggered the notification; the ARQ worker then drains the
pending rows and dispatches each channel (in-app, Telegram, email). Reads
go through `NotificationService`; writes never touch the router.

## Interface

### `outbox.py`

- `NotificationOutbox`
  - `enqueue(db, notification, ...)` — insert a notification row in the caller's transaction.
  - `claim_pending(db, limit, ...)` — claim pending rows for the worker (uses `FOR UPDATE SKIP LOCKED`).
  - `mark_status(db, notification_id, channel, status, ...)` — record a channel's delivery outcome.
- `CHANNELS = ("in_app", "telegram", "email")` — the channel set carried in `delivery_status`.
- `PENDING = "pending"`, `SENDING = "sending"`, `SENT = "sent"`, `FAILED = "failed"`, `DEAD_LETTER = "dead_letter"`, `SKIPPED = "skipped"` — the per-channel delivery states. `skipped` is terminal: the user disabled the channel after the row was written.
- `NotificationOutbox.enqueue` intersects the producer's requested channels with `preferences.effective_channels`: in-app is always present for a member, Telegram/email only when enabled and reachable.
- `DISPATCH_LEASE_SECONDS = 300` — how long a `sending` claim suppresses another attempt; only a crashed worker reaches the expiry.
- `dispatch_lease_deadline()` — the instant an in-flight claim may be retried.
- `NotificationOutbox.begin_dispatch(notification, channel)` — stamps `sending` + `claim_id` + lease and returns the claim token. Call it while holding the row and commit immediately.
- `NotificationOutbox.finalize(notification_id, channel, claim_id, decide)` — re-reads the row under `FOR UPDATE` (`populate_existing`) and writes **only** the owned channel; returns False when the claim was reassigned. This is what keeps a late telegram completion from resetting email's claim on the same row.
- `_empty_entry` — the default entry for a freshly-enqueued channel.

### `preferences.py`

- `ChannelPreferences` — a recipient's Telegram/email toggles plus whether the transports can reach the account (`telegram_linked`, `email_address`).
- `load_member_preferences(session, member_id)` — resolves a member → linked `User`; a ghost row returns `has_user=False` and only in-app is selected.
- `load_user_preferences(session, user)` — the profile API path.
- `effective_channels(requested, preferences)` — the channel keys an outbox row should carry. In-app is mandatory; external channels are optional and availability-gated.
- `preference_allows(preferences, channel)` — the worker re-check for rows already in flight.
- `preference_state(preferences)` — the profile response flags (`in_app`, `telegram`, `email`, linked/available).

### `worker.py`

- `process_notification_outbox(...)` — ARQ cron entry point; drains up to 100 due rows, one row per claim. Each due channel is flipped to `sending` (lease stamped) in its own committed transaction *before* the send, then the outcome is committed; a live lease keeps a concurrent tick from sending the same message again.
- `compute_next_retry_at(attempts, now)` — `now + BACKOFF_SCHEDULE[attempts - 1]`, or `None` when the entry is dead-lettered.
- `_dispatch_one`, `_process_one`, `_dispatchable_channels`, `_transition_entry` — the per-channel dispatch machinery. `_dispatchable_channels` mirrors `outbox._channel_due_clause`: pending/failed past their backoff, plus `sending` claims whose lease expired; `_transition_entry` is the pure next-state function merged by `outbox.finalize` under the row lock.
- `BACKOFF_SCHEDULE = [1 min, 5 min, 30 min, 2 h, 12 h]` — the retry ladder.
- `MAX_ATTEMPTS = len(BACKOFF_SCHEDULE)` — after this many attempts the channel is dead-lettered.
- `CHANNEL_DISPATCHERS = {"in_app": InAppDispatcher, "telegram": TelegramDispatcher, "email": EmailDispatcher}` — the channel → dispatcher mapping.

### `actions/` (actionable notifications)

- `specs.py` — `ACTION_SPECS` (which buttons a type carries) and `links_for`
  (the app and portal destinations). `enqueue` writes `links` into the row, so
  a producer never hand-builds a URL. `cash_out`, `transfer`, `settlement`
  and `event` are the target kinds; event kinds carry `join` / `decline`.
- `digest.py` — a hash of the target's current terms. A link whose target
  changed since minting is refused as `action_superseded`. For an event that
  covers title, status, start, end and location.
- `tokens.py` — the link token: `HMAC(ACTION_TOKEN_SECRET, row fields)`, base64.
  It is **never stored**; the row keeps only the lifecycle. TTL is 30 days.
  `ACTION_TOKEN_SECRET` is optional at boot: when it is unset, `mint_for`
  returns no rows and notifications keep only their deep link.
- `store.py` — mint (same transaction as the notification, scoped to the
  recipient), resolve, revoke (member-scoped on use, target-wide on terminal
  state) and the daily cleanup cron. Event RSVP links are minted only when
  `event_status == "open"` and the recipient has an account; a closed event or
  a ghost gets none.
- `executor.py` — locks the target, re-checks the digest, then calls the
  service that owns the rule (`cast_vote`, `confirm_receipt`, `reject`). The
  token grants identity, never authority; the event executor rejects an actor
  with no account and maps a closed event to `action_target_closed`.
- `routes.py` — `GET /api/notifications/actions/{token}` previews (never
  mutates, so mail scanners are harmless) and `POST` executes once.

### `dispatchers.py`

- `NotificationDispatcher` — abstract base; every channel implementation inherits it. `prepare(...)` resolves the recipient (DB allowed) and `deliver(...)` performs the transport (no DB); `dispatch(...)` is the single-channel convenience path that runs both.
- `InAppDispatcher` — a no-op: the row was already inserted by `NotificationOutbox.enqueue`.
- `ExternalMemberDispatcher` — shared resolution for channels targeting a real user; `prepare` runs `preflight` and loads the member, subclasses return the channel's target (`TelegramTarget`, `EmailTarget`) and read it back in `deliver`.
- `TelegramDispatcher` — sends a Telegram direct message for one notification row.
- `EmailDispatcher` — sends an SMTP email for one notification row.
- `BankDetails` — render-ready bank fields extracted from notification metadata; `display_name`, `bank_short_name`, `from_metadata`.
- `NotificationContent` — reusable rendering of a notification's user-facing content; `from_notification`.
- `_telegram_amount_line`, `_telegram_bank_detail_line`, `_telegram_deep_link_line` — the Telegram body lines (each empty when the piece is absent).
- `_email_plain_amount_line`, `_email_plain_bank_line`, `_email_plain_pay_line` — the plain-text email lines.
- `_email_html_amount_line`, `_email_html_bank_line`, `_email_html_cta` — the HTML email lines.

### `actions.py`

- `NotificationAction` — dataclass with `id`, `label`, `url`, `method`, `variant`, `payload`; `to_dict()`.
- `NotificationMetadata` — carries the list of actions; `to_dict()` returns `{"actions": [...]}`.

### `service.py`

- `NotificationService` — the read side.
  - `list_for_user(...)`, `mark_read_for_user(...)`, `mark_all_read_for_user(...)`
  - `list_for_member(...)`, `mark_read_for_member(...)`, `mark_all_read_for_member(...)`

### `routes.py` — router prefix `/api/notifications`, tag `notifications`

- `GET /api/notifications/me` → `PaginatedResponse[NotificationResponse]` — notifications for the current user across all tenants.
- `PATCH /api/notifications/me/{notification_id}/read` → `MarkReadResponse`.
- `POST /api/notifications/me/read-all` → `MarkReadResponse`.
- `POST /api/notifications/{tenant_id}` → `NotificationResponse` — enqueue a new notification via the outbox.
- `GET /api/notifications/{tenant_id}` → `PaginatedResponse[NotificationResponse]` — unread notifications for the current member.
- `PATCH /api/notifications/{tenant_id}/{notification_id}/read` → `MarkReadResponse`.
- `POST /api/notifications/{tenant_id}/read-all` → `MarkReadResponse`.
- `NotificationCreate`, `MarkReadResponse` — the local request/response models.

## Invariants

- **Enqueue happens in the caller's transaction.** A notification row is
  written alongside the business event, so a rolled-back event leaves no
  orphan notification.
- **Per-channel status is tracked independently.** `delivery_status` is a
  JSONB map keyed by channel; one channel failing does not block the
  others.
- **In-app is mandatory; Telegram/email are opt-in by account.** A ghost
  member gets only `in_app`. A channel turned off while a row sits in retry
  backoff is marked terminal `skipped` by the worker, never sent.
- **A failed channel is retried on a fixed ladder, then dead-lettered.**
  After `MAX_ATTEMPTS` the entry becomes `dead_letter` and `next_retry_at`
  becomes `None`.
- **An unknown channel is dead-lettered inline** rather than silently
  skipped.
- **Dispatchers raise on failure.** The worker turns the exception into a
  `failed` entry plus the next retry time.
- **In-app delivery is a no-op by design** — the row is the delivery.
- **A notification is visible to its member only**, whether it was enqueued
  for a tenant member or for a user across all tenants.
- **The router never writes SQL directly.** Writes go through the outbox;
  reads go through `NotificationService`.

## Side Effects

- Database writes on `notifications` (insert, `delivery_status` updates,
  `is_read` flags).
- Outbound network calls from the dispatchers: the Telegram Bot API for
  `TelegramDispatcher`, SMTP for `EmailDispatcher`.
- The worker claims rows with `FOR UPDATE SKIP LOCKED`, so parallel workers
  never process the same row.
- The worker runs as an ARQ cron (every 5 seconds) — see
  `../../tasks/EGM.md`.

## Verification

- Run: `cd backend && uv run pytest`
