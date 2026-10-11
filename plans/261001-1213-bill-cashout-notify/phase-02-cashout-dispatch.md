# Phase 02: Migrate All Dispatch Sites to Factory + Add Bill Dispatch

## Overview

- **Priority:** P2
- **Status:** Pending
- **Description:** Replace ad-hoc composite construction in **5 existing dispatch sites** with the new `build_default_notification_channels(session, queue)` factory. Inject `ArqQueue()` into every router that constructs a service calling `notification_service.create(...)`. Add the new bill create/close enqueue wiring.

## Context Links

- Contract: [`./contract.md`](./contract.md)
- Factory: `backend/app/services/notifications/factory.py` (from phase-01)
- Current dispatch sites to migrate:
  - `backend/app/services/events/conversion.py:208`
  - `backend/app/services/payments/service.py:411`
  - `backend/app/services/settlements/service.py:732`
  - `backend/app/services/transfers/service.py:201-209`
  - `backend/app/services/cash_outs/service.py` (new dispatch — already designed in earlier rev)
- Reference queue injection: `backend/app/routers/transfers.py:35-38`

## Key Insights

- **All 5 sites converge on the same factory call.** Each becomes a one-line literal replacement.
- Routers that own the session also own the `ArqQueue()` lifecycle → inject once at service construction.
- `CashOutService.dispatch_bill_notifications` calls `build_default_notification_channels(self.session, self.queue)` from inside the worker — but the worker does NOT pass a queue (the worker is the consumer, not the producer). Need a second factory variant OR pass `queue=None` and have `DeferredChannel` gracefully handle `None` queue.

**Worker-side factory variant:** `build_default_notification_channels(session, queue=None)` returns same composite; if `queue is None`, `DeferredChannel.send()` logs warning and returns None (defensive — should never happen since worker doesn't call this factory, only router does).

Actually cleaner: two factories.
- `build_default_notification_channels(session, queue)` — for router-injected services.
- `build_inline_notification_channels(session)` — for workers / places that can't enqueue; returns `[InAppChannel]` only (in-app fires immediately, slow channels skipped with warning).

Even cleaner: single factory that requires `queue` arg. Worker uses a different factory `build_inline_only(session)` that returns just `[InAppChannel]`. Document clearly.

## Requirements

### Functional

- Every service that dispatches notifications accepts `queue: TaskQueue | None = None` in `__init__`.
- Every router that constructs such a service passes `queue=ArqQueue()`.
- Every dispatch site replaces its inline composite/channel construction with `build_default_notification_channels(session, queue)`.
- New `CashOutService.dispatch_bill_notifications(tenant_id, cash_out_id, event)` (called from ARQ worker `send_bill_notification_job`) uses `build_inline_only(session)` since it's already in a worker — re-enqueuing would loop. Or use the new `send_notification_job` directly? — NO, that would re-enqueue telegram/email again. Worker must fire inline.
- Enqueue failures (Redis down) → log error, never raise.

### Non-Functional

- No new pip packages.
- All 5 sites become consistent — single literal `build_default_notification_channels(session, queue)` repeated.

## Architecture

```
Router (5 sites)
  └─ Service(session, queue=ArqQueue())
        └─ build_default_notification_channels(session, queue)
              ├─ InAppChannel          → inline DB write (fast)
              ├─ DeferredChannel("telegram", queue) → ARQ enqueue
              └─ DeferredChannel("email", queue)    → ARQ enqueue
                                                   │
                                                   ▼
                                           ARQ broker
                                                   │
                                                   ▼
                                       send_notification_job
                                                   │
                                                   ▼
                                       open session → channel.send()

Worker (cash-out bill worker)
  └─ CashOutService(session) — no queue
        └─ build_inline_only(session)
              └─ InAppChannel only — no slow channels (worker is already async)
```

**Wait:** the existing `send_debt_notification_job` does fire telegram inline (no DeferredChannel yet). After migration, transfers service is migrated → telegram goes through DeferredChannel → worker fires inline. Same behavior, different path.

For the **new cash-out bill worker**, the worker itself runs `dispatch_bill_notifications` which should use `build_inline_only` to avoid double-enqueueing.

## Related Code Files

### Files modified (5 service sites)
- `backend/app/services/events/conversion.py`
- `backend/app/services/payments/service.py`
- `backend/app/services/settlements/service.py`
- `backend/app/services/transfers/service.py`
- `backend/app/services/cash_outs/service.py`

### Files modified (routers — add `ArqQueue()` injection)
- `backend/app/routers/events.py` (or wherever events router constructs conversion service)
- `backend/app/routers/payments.py`
- `backend/app/routers/settlements.py`
- `backend/app/routers/transfers.py`
- `backend/app/routers/cash_outs.py`

### Files modified (cash-out bill worker job)
- `backend/app/tasks/worker.py` — add `send_bill_notification_job` calling `dispatch_bill_notifications`.

## Implementation Steps

### Step A — Add `build_inline_only` factory

In `backend/app/services/notifications/factory.py`, append:
```python
def build_inline_only(session: AsyncSession) -> CompositeNotificationChannel:
    """For workers / places where re-enqueue is impossible. In-app only."""
    return CompositeNotificationChannel([InAppChannel(session)])
```
Update `__init__.py` to re-export.

### Step B — Migrate each dispatch site

Pattern for each site:
1. Add `queue: TaskQueue | None = None` to service `__init__`.
2. Replace channel construction with `build_default_notification_channels(self.session, self.queue)`.
3. If site originally imported `CompositeNotificationChannel`, `InAppChannel`, `TelegramChannel` directly — remove those imports.
4. If `TelegramChannel` is still needed elsewhere in the same file, keep the import.

#### Site 1: `events/conversion.py:208`
- Original: `NotificationService(InAppChannel(db))` — only InApp today.
- Replace with: `NotificationService(build_default_notification_channels(db, queue))`.
- Requires `__init__` of the conversion service to accept `queue`.
- Find the router that constructs this service → inject `ArqQueue()`.

#### Site 2: `payments/service.py:411`
- Original: `channel = InAppChannel(self.db)`.
- Replace with: `notif_service = NotificationService(build_default_notification_channels(self.db, self.queue))`.
- Add `queue` to `__init__`.
- Router injects `ArqQueue()`.

#### Site 3: `settlements/service.py:732`
- Same as payments.

#### Site 4: `transfers/service.py:201-209`
- Original uses composite `[InAppChannel, TelegramChannel]` inline.
- Replace with: `notif_service = NotificationService(build_default_notification_channels(self.session, self.queue))`.
- Add `queue` to `__init__` (TransferService already takes `queue: TaskQueue | None = None` per `cash_outs/service.py:728` pattern? — confirm; if not, add).
- Router `transfers.py:35-38` already injects `ArqQueue()` — confirm.

#### Site 5: `cash_outs/service.py` (new)
- Add `queue: TaskQueue | None = None` to `__init__`.
- Replace `create()` end (line 126) with enqueue:
  ```python
  if self.queue is not None:
      await self.queue.enqueue(
          "send_bill_notification_job",
          str(cash_out.tenant_id),
          str(cash_out.id),
          "created",
      )
  ```
- Replace `close()` end (line 153) with enqueue for `"closed"`.
- Add `dispatch_bill_notifications(tenant_id, cash_out_id, event)` public method (uses `build_inline_only`).
- Add `_get_participant_shares(self, cash_out)` helper.

### Step C — Router queue injection

Find every router file that constructs one of the 5 services and add:
```python
from app.tasks.queue import ArqQueue
...
service = SomeService(db, queue=ArqQueue(), ...)
```

For `cash_outs.py`: 2 sites (`create_cash_out` line 31, `close_cash_out` line 161).

### Step D — Worker bill job

In `backend/app/tasks/worker.py`, add:
```python
async def send_bill_notification_job(
    ctx: dict,
    tenant_id: str,
    cash_out_id: str,
    event: str,  # "created" | "closed"
) -> None:
    logger.info(f"ARQ worker send_bill_notification_job cash_out={cash_out_id} event={event}")
    try:
        async with async_session() as session:
            service = CashOutService(session)
            await service.dispatch_bill_notifications(
                tenant_id=uuid.UUID(tenant_id),
                cash_out_id=uuid.UUID(cash_out_id),
                event=event,
            )
            await session.commit()
        logger.info(f"ARQ worker finished send_bill_notification_job")
    except Exception as e:
        logger.error(f"ARQ worker error in send_bill_notification_job: {e}", exc_info=True)
        raise
```
Register: `WorkerSettings.functions = [send_debt_notification_job, send_notification_job, send_bill_notification_job]`.

## Todo List

- [ ] Add `build_inline_only` to factory
- [ ] Migrate `events/conversion.py` site
- [ ] Migrate `payments/service.py` site
- [ ] Migrate `settlements/service.py` site
- [ ] Migrate `transfers/service.py` site
- [ ] Add new `cash_outs/service.py` dispatch
- [ ] Add `dispatch_bill_notifications` + `_get_participant_shares` to `cash_outs/service.py`
- [ ] Inject `ArqQueue()` into 5 router files
- [ ] Add `send_bill_notification_job` to `worker.py`
- [ ] Register new job in `WorkerSettings.functions`

## Success Criteria

- All 5 service sites accept `queue` param and use the factory.
- All 5 router sites pass `ArqQueue()`.
- Cash-out `create()` enqueues `"send_bill_notification_job"` with event=`"created"` (mock queue).
- Cash-out `close()` enqueues with event=`"closed"`.
- `dispatch_bill_notifications` uses `build_inline_only`.
- `send_bill_notification_job` registered.

## Risk Assessment

- **Hidden call sites missed:** grep for `InAppChannel`, `CompositeNotificationChannel`, `NotificationChannel` to find all references. Some sites may construct notification differently (e.g., direct `Notification(...)` model creation).
- **Router does not currently instantiate the service:** some services are constructed inside other services (`TransferService(self.session, queue=...)` inside `cash_outs/service.py:728`). Must walk dependency chain.
- **Existing test mocks bypass factory:** tests that mock `InAppChannel` directly will break. Update them to mock at `build_default_notification_channels` level.

## Security Considerations

- Queue payload contains `title`, `message` strings — server-controlled at dispatch site, no PII leak beyond `member_id` and `tenant_id` (UUIDs only).
- Worker reconstructs channel from whitelist name → no payload injection.

## Next Steps

- Phase 03: tests for new infra + all migrated sites.
