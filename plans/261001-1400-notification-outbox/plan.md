# Notification Outbox Rewrite

**Date:** 2026-10-01
**Status:** Draft — awaiting approval
**Owner:** Backend notifications

## Outcome

Replace the channel-strategy + composite/deferred architecture with a transactional
outbox. Notification rows carry per-channel delivery status in a JSONB column; a
single ARQ cron worker drains pending deliveries in parallel and updates status
with exponential-backoff retry.

## Constraints

- Business writes must insert the Notification row in the same transaction as the
  domain event (cash-out close, debt creation, transfer request, etc.) — no
  lost-on-crash notifications.
- Channel dispatch must not block the request that created the notification.
- Retry must be durable across worker restarts.
- Existing router/UI reads of the Notification table keep working unchanged.

## Non-goals

- Multi-tenant worker isolation (single worker pool is fine for current scale).
- WAL-based logical decoding (deferred — ARQ polling is sufficient).
- Notification preferences UI (channel enable/disable lives in code for now).

## Schema (option A — JSONB on `notifications`)

```sql
ALTER TABLE notifications
  ADD COLUMN delivery_status JSONB NOT NULL DEFAULT '{}'::jsonb;

-- Partial expression index for the worker poll query
CREATE INDEX ix_notifications_pending_any
  ON notifications (created_at)
  WHERE EXISTS (
    SELECT 1 FROM jsonb_each(delivery_status) v
    WHERE v.value->>'status' = 'pending'
      AND (v.value->>'next_retry_at' IS NULL
           OR (v.value->>'next_retry_at')::timestamptz <= NOW())
  );
```

Per-channel entry shape:
```json
{
  "in_app":    {"status": "sent",    "attempts": 1, "delivered_at": "2026-10-01T12:00:00Z", "last_error": null, "next_retry_at": null},
  "telegram":  {"status": "pending", "attempts": 0, "delivered_at": null,                  "last_error": null, "next_retry_at": null},
  "email":     {"status": "failed",  "attempts": 5, "delivered_at": null,                  "last_error": "smtp timeout", "next_retry_at": null}
}
```

Status values: `pending`, `sent`, `failed`, `dead_letter`.

## Files

| File | Change |
|---|---|
| `backend/app/models/notification.py` | Add `delivery_status: JSONB` |
| `backend/alembic/versions/033_notification_delivery_status.py` | New migration |
| `backend/app/services/notifications/outbox.py` | NEW: write + poll + mark |
| `backend/app/services/notifications/channels/in_app.py` | Rewrite: no INSERT, dispatch from row, mark sent |
| `backend/app/services/notifications/channels/telegram.py` | Rewrite: dispatch from row, mark sent/failed |
| `backend/app/services/notifications/channels/email.py` | Rewrite: same |
| `backend/app/services/notifications/service.py` | Collapse: outbox writer only |
| `backend/app/services/notifications/composite.py` | DELETE |
| `backend/app/services/notifications/deferred.py` | DELETE |
| `backend/app/services/notifications/factory.py` | DELETE (replaced by outbox writer) |
| `backend/app/tasks/worker.py` | Add `process_notification_outbox` cron job, keep `send_bill_notification_job` |
| `backend/app/routers/notifications.py` | Drop `InAppChannel(db)` wrappers; pass session to service |
| Domain callers (events, payments, settlements, transfers, cash_outs) | Signature stays; drop `queue` param where unused |

## Phases

### Phase 01 — Schema + outbox writer
- Alembic migration adds `delivery_status` JSONB + partial index.
- New `NotificationOutbox` service with `enqueue(tenant_id, member_id, type, title, message, notif_metadata, channels)` → INSERT row with `delivery_status[ch] = {status: pending, attempts: 0, next_retry_at: NOW()}`.
- `NotificationOutbox.claim_pending(limit=100)` → `SELECT ... FOR UPDATE SKIP LOCKED`.
- `NotificationOutbox.mark_status(notif_id, channel, status, error=None)` → UPDATE JSONB path.
- Tests: enqueue creates row with correct JSONB; claim returns + locks pending; mark_status updates correctly.

### Phase 02 — Channel dispatchers become pure
- Each channel exposes `dispatch(notification: Notification) -> None` (raises on failure).
- InAppChannel: dispatch is no-op (row already inserted at enqueue), mark sent.
- TelegramChannel: send via Bot API, raise on failure.
- EmailChannel: send via SMTP, raise on failure.
- Tests: each channel raises on failure; marks sent on success.

### Phase 03 — Worker cron + retry backoff
- `process_notification_outbox` ARQ job (scheduled every 5s):
  1. `claim_pending(limit=100)`
  2. For each notif, gather `dispatch(channel)` tasks for pending channels in parallel.
  3. On success: mark sent.
  4. On exception: increment attempts, set `next_retry_at` per backoff schedule; after 5 failures → dead_letter.
  5. Commit per notification.
- Backoff schedule: `1m → 5m → 30m → 2h → 12h` (5 attempts, then dead_letter).
- Tests: backoff math; dead_letter after 5 attempts; per-channel isolation (one channel failing doesn't block others).

### Phase 04 — Delete obsolete code
- Delete `composite.py`, `deferred.py`, `factory.py`, `build_inline_only`, `build_default_notification_channels`, `build_worker_channels`, `DeferredChannel`, `send_notification_job`, `send_bill_notification_job`.
- Simplify `NotificationService` (outbox writer only; drop CRUD methods that move to router-level queries).
- Update routers to call outbox writer.
- Update domain callers (events, payments, settlements, transfers, cash_outs) to call `NotificationOutbox.enqueue` instead of `NotificationService.create(channel(...))`.

### Phase 05 — Verification
- Full test suite green.
- End-to-end: create cash-out, close, assert: in-app row visible immediately; telegram/email rows transition `pending → sent` within 5s; failed channel retries with backoff.
- Migration runs cleanly up + down.

## Acceptance

- `POST /api/bills/.../close` returns within 200ms regardless of channel availability.
- Worker restart with pending rows → drains within 5s.
- Failed SMTP retries 5x over ~14h then dead-letters.
- No code references to `CompositeChannel`, `DeferredChannel`, `build_*` factory functions.
