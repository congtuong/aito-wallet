<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-10-01 | Updated: 2026-10-01 -->

# Notifications Service

## Purpose
Transactional outbox for cross-channel notification delivery. Writes happen in the same DB transaction as the triggering business event; an ARQ cron drains pending rows and dispatches to channels.

## Key Files
| File | Description |
|------|-------------|
| `outbox.py` | `NotificationOutbox` — `enqueue()` writes a `Notification` row with per-channel `delivery_status`; `claim_pending()` + `mark_status()` used by the worker |
| `dispatchers.py` | Channel implementations: `InAppDispatcher`, `TelegramDispatcher`, `EmailDispatcher`. All inherit `NotificationDispatcher` ABC. Subclass `ExternalMemberDispatcher` for channels that resolve a member + user |
| `worker.py` | `process_notification_outbox` — ARQ cron (every 5s) that claims one row at a time with `FOR UPDATE SKIP LOCKED`, flips each due channel to `sending` (leased, committed) before the send, marks the outcome, applies exponential backoff |
| `service.py` | `NotificationService` — read-side (list/mark-read) via `SQLAlchemyRepository`. Used by the router |
| `actions.py` | `NotificationAction` dataclass + `NotificationMetadata` wrapper for interactive notification buttons (serialized into `notification.notif_metadata`) |
| `routes.py` | The FastAPI router for this service — the HTTP surface of `NotificationService`. `courtpay/routers/notifications.py` re-exports it as a shim |
| `__init__.py` | Package docstring only |

## For AI Agents

### Working In This Directory
- Writes go through `NotificationOutbox.enqueue()` — never insert `Notification` rows directly in domain code
- Channels dispatch from `Notification` rows (not loose args) so the outbox is the single source of truth
- All dispatchers RAISE on failure; the worker captures the error, marks the channel `pending`/`failed`, and schedules retry via backoff schedule in `worker.py`
- A channel is `sending` while a worker is actually delivering it. That claim (`claim_id` + `lease_expires_at`) is committed BEFORE the send, so a crashed worker leaves a lease (`DISPATCH_LEASE_SECONDS`) instead of a row that looks unsent — the message is retried only once the lease expires. Never dispatch a channel whose lease is still live.
- Finish a channel with `outbox.finalize(...)`, never by writing `delivery_status` yourself: `finalize` re-reads the row under `FOR UPDATE` and merges only the channel whose `claim_id` still matches. A whole-map write from memory resets another worker's claim on the same row (lost update → duplicate send).
- Dispatchers inherit `NotificationDispatcher` ABC. For channels targeting a real user, inherit `ExternalMemberDispatcher` — it implements `prepare()` (preflight + member lookup) and hands the resolved target to `deliver()`
- Two phases, two rules: `prepare()` may query the database and is called **serially** per row (one `AsyncSession`, no concurrent use); `deliver()` performs the transport and MUST NOT touch the database, because the worker runs those calls in parallel
- Notification types are strings: `"cash_out_created"`, `"cash_out_closed"`, `"event_converted"`, `"payment_received"`, etc.
- Read-side (`NotificationService`) uses `SQLAlchemyRepository` — do NOT call `db.execute` from the router

### Testing Requirements
- Outbox writer: row created with correct `delivery_status` per channel
- Dispatchers: each channel raises on misconfig + on missing recipient
- Worker: pending → sent, retry path with backoff, dead-letter after 5 attempts, parallel channels
- See `tests/test_notification_*.py`

### Common Patterns
- **Enqueue**: `NotificationOutbox(db).enqueue(tenant_id=..., member_id=..., type=..., title=..., channels=("in_app", "telegram"))`
- **Add new channel**: subclass `NotificationDispatcher` (or `ExternalMemberDispatcher`); register in `worker.CHANNEL_DISPATCHERS`
- **Action metadata**: pass `notif_metadata={"actions": [NotificationAction(...).to_dict()]}` to `enqueue()`, plus the target id (`cash_out_id` / `payment_id` / `batch_id`). `enqueue` then mints the link rows and writes the audience `links`; never put a token in `notif_metadata` — the read API returns it verbatim
- **Action links**: TTL 30 days; `GET /api/notifications/actions/{token}` previews, `POST` executes once. Email and Telegram render the buttons; the web app keeps using its JWT actions

## Dependencies

### Internal
- `../../models/notification.py` — `Notification` model + `delivery_status` JSONB column
- `../../models/tenant_member.py` — `TenantMember`
- `../../models/user.py` — `User`
- `../../models/agents.py` — `TelegramLink`
- `../../shared/repository.py` — `SQLAlchemyRepository`

### External
- sqlalchemy (AsyncSession, JSONB)
- arq (cron job registry in `tasks/worker.py`)
- httpx (Telegram Bot API)
- smtplib / email.message (SMTP)

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
