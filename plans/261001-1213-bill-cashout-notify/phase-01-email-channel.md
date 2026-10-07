# Phase 01: Notification Infra — Email + Deferred + Factory + Worker

## Overview

- **Priority:** P2
- **Status:** Pending
- **Description:** Build the slow-channel infrastructure that makes all notifications ARQ-deferrable transparently:
  - `EmailChannel` — new SMTP channel class.
  - `DeferredChannel` — wrapper that turns any channel into an ARQ-enqueued proxy.
  - `build_default_notification_channels(session, queue)` — factory for the standard composite literal.
  - `send_notification_job` — single scalable ARQ worker job that re-opens session and runs the named slow channel.

## Context Links

- Contract: [`./contract.md`](./contract.md)
- Protocols: `backend/app/services/notifications/protocols.py`
- Reference channel (Telegram): `backend/app/services/notifications/telegram.py`
- Existing ARQ job: `backend/app/tasks/worker.py:12-49` (`send_debt_notification_job`)
- ARQ queue: `backend/app/tasks/queue.py:20-42`

## Key Insights

- `InAppChannel` is fast (single DB insert) → stays inline at the call site.
- `TelegramChannel` and `EmailChannel` are slow (network I/O) → must be deferred to worker.
- `DeferredChannel` makes deferral transparent: existing call sites change one literal (`[InApp, Telegram]` → `[InApp, Deferred(Telegram), Deferred(Email)]`), no logic changes.
- `DeferredChannel.send()` payload = `(channel_name, member_id, title, message, tenant_id, type, notif_metadata)` — all JSON-serializable. UUIDs cast to str.
- `send_notification_job` is generic: takes `channel_name ∈ {"telegram", "email"}`, opens fresh `async_session()`, reconstructs the channel, calls `send()`. Adding a 4th slow channel = factory change only.
- The factory `build_default_notification_channels(session, queue)` is the single source of truth for the channel list. Every dispatch site uses it.
- Existing legacy `send_debt_notification_job` stays untouched. New `send_notification_job` is the scalable path.

## Requirements

### Functional — `EmailChannel`

- Constructor `(session: AsyncSession)`.
- `send()` resolves `TenantMember` → `User.email` via SQL.
- Sends HTML email via `smtplib.SMTP` wrapped in `asyncio.to_thread`.
- Missing SMTP config → `logger.warning(...)` + return `None`.
- Send errors → `logger.error(...)` + return `None` (never raise).

### Functional — `DeferredChannel`

- Constructor `(channel_name: str, queue: TaskQueue)`.
- `send()` enqueues `send_notification_job` with `channel_name` + all original kwargs (UUIDs → str).
- Enqueue failure → log error, return `None` (never raise).
- Returns `None` (no DB id — in-app id is returned by the underlying in-app channel in the composite, not the deferred one).

### Functional — Factory

- `build_default_notification_channels(session, queue) -> CompositeNotificationChannel` returns `[InAppChannel, DeferredChannel("telegram", queue), DeferredChannel("email", queue)]`.
- Lives in `backend/app/services/notifications/factory.py`.
- Re-exported from `__init__.py`.

### Functional — `send_notification_job`

- `async def send_notification_job(ctx, channel_name, member_id, title, message, tenant_id, type, notif_metadata=None) -> None`.
- Opens `async with async_session() as session`.
- Constructs channel by name:
  - `"telegram"` → `TelegramChannel(session)`
  - `"email"` → `EmailChannel(session)`
  - else → `logger.error(...)` + raise `ValueError`.
- Calls `await channel.send(member_id=UUID(member_id), title, message, tenant_id=UUID(tenant_id), type, notif_metadata=notif_metadata)`.
- Commits session.
- Exceptions re-raised for ARQ retry.

### Non-Functional

- No new pip packages.
- All four new artifacts compile cleanly.

## Architecture

```
CompositeNotificationChannel.send()
        │
        ├── InAppChannel.send()                  → DB row (inline, fast)
        ├── DeferredChannel("telegram").send()   → ARQ enqueue
        │       │
        │       ▼  ARQ broker
        │   send_notification_job(channel_name="telegram", ...)
        │       │
        │       └─ open async_session → TelegramChannel.send() → httpx to Telegram
        │
        └── DeferredChannel("email").send()      → ARQ enqueue
                │
                ▼  ARQ broker
            send_notification_job(channel_name="email", ...)
                │
                └─ open async_session → EmailChannel.send() → asyncio.to_thread(smtplib)
```

## Related Code Files

- **Create:** `backend/app/services/notifications/email.py` — `EmailChannel` class.
- **Create:** `backend/app/services/notifications/deferred.py` — `DeferredChannel` class.
- **Create:** `backend/app/services/notifications/factory.py` — `build_default_notification_channels(session, queue)` factory.
- **Modify:** `backend/app/services/notifications/__init__.py` — re-export factory.
- **Modify:** `backend/app/tasks/worker.py` — add `send_notification_job` + register in `WorkerSettings.functions`.

## Implementation Steps

### Step A — `EmailChannel`

1. Create `backend/app/services/notifications/email.py`:
   ```python
   import asyncio
   import html
   import logging
   import smtplib
   import uuid
   from email.message import EmailMessage
   from sqlalchemy import select
   from sqlalchemy.ext.asyncio import AsyncSession

   from app.config import settings
   from app.models.tenant_member import TenantMember
   from app.models.user import User
   from app.services.notifications.protocols import NotificationChannel

   logger = logging.getLogger(__name__)


   class EmailChannel(NotificationChannel):
       """Email notification channel. Resolves user email and sends via SMTP."""

       def __init__(self, session: AsyncSession):
           self.session = session

       async def send(self, member_id, title, message, tenant_id, type, notif_metadata=None):
           if not settings.EMAIL_ENABLED or not settings.SMTP_HOST:
               logger.warning("Email disabled or SMTP not configured, skipping email to member %s", member_id)
               return None

           stmt = select(TenantMember).where(TenantMember.id == member_id)
           member = (await self.session.execute(stmt)).scalar_one_or_none()
           if not member or not member.user_id:
               logger.warning("Member %s missing or has no user_id, skipping email", member_id)
               return None

           user = await self.session.get(User, member.user_id)
           if not user or not user.email:
               logger.warning("User %s has no email, skipping email", member.user_id)
               return None

           email_msg = self._build_message(
               to_email=user.email,
               member_name=member.name,
               title=title,
               message=message,
               tenant_id=tenant_id,
           )
           try:
               await asyncio.to_thread(self._send_sync, email_msg)
           except Exception as e:
               logger.error("Email send failed for member %s: %s", member_id, e, exc_info=True)
           return None

       def _build_message(self, *, to_email, member_name, title, message, tenant_id):
           m = EmailMessage()
           m["Subject"] = title
           m["From"] = settings.EMAIL_FROM
           m["To"] = to_email
           body = (
               f"Xin chào {member_name},\n\n"
               f"{message}\n\n"
               f"Xem chi tiết: {settings.FRONTEND_URL}/t/{tenant_id}/debts\n"
           )
           m.set_content(body)
           html_body = (
               f"<p>Xin chào <b>{html.escape(member_name)}</b>,</p>"
               f"<p>{html.escape(message)}</p>"
               f'<p><a href="{settings.FRONTEND_URL}/t/{tenant_id}/debts">Xem chi tiết</a></p>'
           )
           m.add_alternative(html_body, subtype="html")
           return m

       def _send_sync(self, message: EmailMessage):
           with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as smtp:
               if settings.SMTP_USE_TLS:
                   smtp.starttls()
               if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                   smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
               smtp.send_message(message)
   ```

### Step B — `DeferredChannel`

1. Create `backend/app/services/notifications/deferred.py`:
   ```python
   import logging
   import uuid
   from app.tasks.queue import TaskQueue

   logger = logging.getLogger(__name__)


   class DeferredChannel:
       """Wraps a slow channel: enqueues to ARQ instead of executing inline."""

       def __init__(self, channel_name: str, queue: TaskQueue):
           self.channel_name = channel_name
           self.queue = queue

       async def send(
           self, member_id, title, message, tenant_id, type, notif_metadata=None,
       ):
           try:
               await self.queue.enqueue(
                   "send_notification_job",
                   self.channel_name,
                   str(member_id),
                   title,
                   message,
                   str(tenant_id),
                   type,
                   notif_metadata or {},
               )
           except Exception as e:
               logger.error(
                   "Failed to enqueue %s notification for member %s: %s",
                   self.channel_name, member_id, e, exc_info=True,
               )
           return None
   ```

### Step C — Factory

1. Create `backend/app/services/notifications/factory.py`:
   ```python
   from sqlalchemy.ext.asyncio import AsyncSession
   from app.services.notifications.composite import CompositeNotificationChannel
   from app.services.notifications.in_app import InAppChannel
   from app.services.notifications.deferred import DeferredChannel
   from app.tasks.queue import TaskQueue


   def build_default_notification_channels(
       session: AsyncSession,
       queue: TaskQueue,
   ) -> CompositeNotificationChannel:
       """Standard composite: in-app inline, telegram + email deferred to ARQ."""
       return CompositeNotificationChannel([
           InAppChannel(session),
           DeferredChannel("telegram", queue),
           DeferredChannel("email", queue),
       ])
   ```
2. Edit `backend/app/services/notifications/__init__.py`:
   ```python
   from app.services.notifications.factory import build_default_notification_channels
   ```

### Step D — ARQ Worker Job

1. Edit `backend/app/tasks/worker.py`:
   - Add imports: `from app.services.notifications.email import EmailChannel`, `from app.services.notifications.telegram import TelegramChannel`.
   - Add new job:
     ```python
     async def send_notification_job(
         ctx: dict,
         channel_name: str,
         member_id: str,
         title: str,
         message: str,
         tenant_id: str,
         type: str,
         notif_metadata: dict | None = None,
     ) -> None:
         """ARQ worker job: executes one slow-channel notification (telegram or email)."""
         logger.info(f"ARQ worker starting send_notification_job channel={channel_name} member={member_id}")
         try:
             async with async_session() as session:
                 if channel_name == "telegram":
                     channel = TelegramChannel(session)
                 elif channel_name == "email":
                     channel = EmailChannel(session)
                 else:
                     logger.error(f"Unknown channel_name: {channel_name}")
                     raise ValueError(f"Unknown channel_name: {channel_name}")

                 await channel.send(
                     member_id=uuid.UUID(member_id),
                     title=title,
                     message=message,
                     tenant_id=uuid.UUID(tenant_id),
                     type=type,
                     notif_metadata=notif_metadata,
                 )
                 await session.commit()
             logger.info(f"ARQ worker finished send_notification_job channel={channel_name}")
         except Exception as e:
             logger.error(f"ARQ worker error in send_notification_job: {e}", exc_info=True)
             raise
     ```
   - Register: `WorkerSettings.functions = [send_debt_notification_job, send_notification_job]`.

## Todo List

- [ ] Create `backend/app/services/notifications/email.py`
- [ ] Create `backend/app/services/notifications/deferred.py`
- [ ] Create `backend/app/services/notifications/factory.py`
- [ ] Update `backend/app/services/notifications/__init__.py`
- [ ] Add `send_notification_job` to `backend/app/tasks/worker.py`
- [ ] Register job in `WorkerSettings.functions`

## Success Criteria

- All 4 new files importable without error.
- `isinstance(EmailChannel(session), NotificationChannel)` is True.
- `isinstance(DeferredChannel("telegram", mock_queue), object)` — duck-typed, no protocol.
- `build_default_notification_channels(session, queue)` returns composite with 3 channels: `InAppChannel`, `DeferredChannel("telegram", queue)`, `DeferredChannel("email", queue)`.
- `send_notification_job` registered in `WorkerSettings.functions`.

## Risk Assessment

- **DeferredChannel doesn't implement `NotificationChannel` protocol:** by design — it returns `None` always, never raises, and the composite swallows that. Documented.
- **ARQ enqueue inside `CompositeNotificationChannel`:** `asyncio.gather` in `composite.py:32` awaits deferred channels → enqueue is async and fast (Redis pub). No event-loop block.
- **Worker session lifecycle:** fresh `async_session()` per job, committed at end. Failed jobs re-raised → ARQ retry.

## Security Considerations

- HTML escape on user-controlled strings (`html.escape(member_name)`, `html.escape(message)`) — prevents injection.
- Channel name whitelist (`"telegram" | "email"`) — prevents job arg injection.

## Next Steps

- Phase 02: migrate all 5 dispatch sites to factory.
