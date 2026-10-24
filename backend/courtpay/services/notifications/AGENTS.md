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
| `worker.py` | `process_notification_outbox` — ARQ cron (every 5s) that claims rows with `FOR UPDATE SKIP LOCKED`, dispatches pending channels, marks status, applies exponential backoff |
| `service.py` | `NotificationService` — read-side (list/mark-read) via `SQLAlchemyRepository`. Used by the router |
| `actions.py` | `NotificationAction` dataclass + `NotificationMetadata` wrapper for interactive notification buttons (serialized into `notification.notif_metadata`) |
| `routes.py` | The FastAPI router for this service — the HTTP surface of `NotificationService`. `courtpay/routers/notifications.py` re-exports it as a shim |
| `__init__.py` | Package docstring only |

## For AI Agents

### Working In This Directory
- Writes go through `NotificationOutbox.enqueue()` — never insert `Notification` rows directly in domain code
- Channels dispatch from `Notification` rows (not loose args) so the outbox is the single source of truth
- All dispatchers RAISE on failure; the worker captures the error, marks the channel `pending`/`failed`, and schedules retry via backoff schedule in `worker.py`
- Dispatchers inherit `NotificationDispatcher` ABC. For channels targeting a real user, inherit `ExternalMemberDispatcher` — provides `preflight()` + `send_to_user(notification, member)` contract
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
- **Action metadata**: pass `notif_metadata={"actions": [NotificationAction(...).to_dict()]}` to `enqueue()`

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
