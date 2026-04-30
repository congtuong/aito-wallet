<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# Notifications Service

## Purpose
Orchestrates notification delivery to tenant members using the Strategy pattern. Defines a `NotificationChannel` protocol that abstracts how notifications are delivered. Currently implements an in-app channel that persists notifications to the database. The service creates notifications for key events (payments verified, cash outs closed, transfers received) and provides query operations for listing and marking notifications as read.

## Key Files
| File | Description |
|------|-------------|
| `service.py` | `NotificationService` — send notification to member(s), list by member, mark read, mark all read. Delegates actual delivery to `NotificationChannel` implementation |
| `protocols.py` | `NotificationChannel` protocol — `async def send(member_id, title, message, tenant_id, type) -> uuid.UUID | None`. Returns notification ID if stored |
| `in_app.py` | `InAppChannel` — stores `Notification` record in database with `is_read=False`. Takes `AsyncSession` in constructor |
| `actions.py` | `NotificationAction` dataclass (id, label, url, method, variant, payload) for interactive notification buttons. `NotificationMetadata` class wrapping a list of actions with dict serialization |
| `__init__.py` | Package init |

## For AI Agents

### Working In This Directory
- The service can use multiple channels in the future (email, push, SMS) by adding new `NotificationChannel` implementations.
- `InAppChannel` is the current default. It creates a `Notification` model instance and flushes to the session.
- Notification types are strings: "payment", "cash_out", "transfer", "member", etc.
- The service is called by other domain services after key events, not directly by routers (except for list/mark-read).
- **Action metadata**: Notifications can carry interactive action metadata (via `NotificationMetadata` / `NotificationAction` from `actions.py`) enabling UI buttons like "Verify Payment" directly in the notification. Actions are serialized as dicts into the notification's metadata field.

### Testing Requirements
- Test notification creation, listing by member, mark read, mark all read.
- Test that `InAppChannel.send()` creates a notification with `is_read=False`.
- See `tests/test_notifications.py` for coverage.

### Common Patterns
- **Sending a notification**: `channel = InAppChannel(db); notification_id = await channel.send(member_id, title, message, tenant_id, type)`.
- **Listing**: Query `Notification` filtered by `member_id`, ordered by `created_at` descending.
- **Mark read**: Update `is_read = True` on specific notification or all for a member.

## Dependencies

### Internal
- `../../models/notification.py` — `Notification` model
- `../../shared/repository.py` — `SQLAlchemyRepository`

### External
- sqlalchemy (AsyncSession)
- uuid

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
