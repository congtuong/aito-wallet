# Bill + Cash-Out Notify Contract

**Date:** 2026-10-01
**Slug:** bill-cashout-notify
**Status:** brainstorm accepted → ready for plan (rev 2 — global scope, ARQ-deferred slow channels)

## Outcome

When a **cash-out (bill) is created** → notify `paid_by` (the person who fronted the money).
When a **cash-out closes** → notify every participant with their individual share.
Each affected member gets **email always**; if user has linked Telegram, **also** send telegram DM.
Existing in-app notification persists via the existing `InAppChannel`.

**Global rule:** only `InAppChannel` fires inline (DB insert, fast). All slow channels (`TelegramChannel`, `EmailChannel`) are deferred to the ARQ worker. Applied uniformly across **every** notification dispatch site, not just bill/cashout.

## Constraints

- Reuse `CompositeNotificationChannel` and existing channel classes unchanged — only the channel-list construction changes.
- New `DeferredChannel` wrapper: when `send()` is called, it enqueues an ARQ job instead of executing. Transparent to existing callers.
- New generic ARQ job `send_notification_job(channel_name, ...)` opens fresh `async_session()`, reconstructs the named channel, calls `send()`. Scales to N slow channels without adding new jobs.
- `InAppChannel` stays inline — DB insert is fast.
- Enqueue failures (Redis down) → `logger.error(...)`, never raise. Primary transaction must not break.
- Worker re-opens session per job → safe against tampered payloads (worker re-fetches from DB where possible; channel_name + UUIDs are the only payload).
- Existing `send_debt_notification_job` in `worker.py` stays untouched (legacy). New `send_notification_job` is the scalable replacement.

## Non-goals

- No frontend / UI changes.
- No notification preferences / opt-in toggles.
- No retry queue / dead-letter beyond ARQ defaults.
- No SMS / push channels.
- No notification on cancel / edit / delete / transfer-ownership.
- No dedup table for ARQ retries (defer; ARQ retry semantics cover transient failures only).

## Acceptance criteria

1. `POST /api/tenants/{tenant_id}/cash-outs` → `paid_by` receives in-app row inline; telegram DM + email dispatched via ARQ worker.
2. `POST /api/tenants/{tenant_id}/cash-outs/{id}/close` → every non-payer participant receives in-app row inline; telegram DM + email dispatched via ARQ worker per recipient.
3. Every existing dispatch site (`events/conversion.py`, `payments/service.py`, `settlements/service.py`, `transfers/service.py`, `cash_outs/service.py`) uses a single factory `build_default_notification_channels(session, queue)` returning composite `[InAppChannel, DeferredChannel(TelegramChannel), DeferredChannel(EmailChannel)]`.
4. InApp rows visible in DB immediately after API response (no worker wait).
5. Telegram DM + email visible in user inbox asynchronously (worker dispatch).
6. Redis down → in-app still fires, telegram + email skipped silently (logged error).
7. `EmailChannel.send()` returns `None` when `EMAIL_ENABLED=False` or `SMTP_HOST` unset; logs `logger.warning(...)` per call.
8. `TelegramChannel.send()` existing behavior unchanged (silent skip when no link).
9. `send_notification_job` accepts `channel_name` ∈ `{"telegram", "email"}`; reopens session; reconstructs channel; calls `send()`. Failures re-raised for ARQ retry.
10. Backend tests cover the new factory, the `DeferredChannel` enqueue behavior, the worker job end-to-end, and the cash-out `create`/`close` enqueue wiring.

## Trade-offs

**How to defer slow channels** — 2 options:

1. **Per-call-site manual enqueue** — each of 5 dispatch sites enqueues telegram + email jobs after the inline in-app. Explicit but repeats 10+ lines × 5 sites. Hard to keep consistent.
2. **`DeferredChannel` wrapper + factory** — new wrapper makes slow channels transparently deferred. Composite literal stays a single line per site. One worker job handles N channels. Scales.

→ **Pick (2).** Wrapper is KISS + DRY. Adding a 4th slow channel = one line in factory, zero call-site changes.

**Better approaches: none** — wrapper is the standard pattern for transparent deferral.

## Locked decisions

- Recipients: **create → `paid_by` only**; **close → all participants (excluding `paid_by`)**.
- Missing SMTP → log warning (loud enough for ops, quiet enough not to break UX).
- InApp inline; Telegram + Email deferred via wrapper.
- One worker job `send_notification_job` handles all slow channels (scales to N).
- Factory `build_default_notification_channels(session, queue)` is the single source of truth for the channel list.

## Open risks

- `smtplib.SMTP` is sync → wrapped in `asyncio.to_thread` in `EmailChannel.send()`.
- ARQ worker idempotency: if a job runs twice (retry), `Notification` rows are safe (in-app fires once before enqueue); telegram/email may duplicate. Decision deferred — accept risk for v1.
- Per-member loop in close → N enqueues. Acceptable for typical group sizes (≤20).

## Files touched (predicted)

- New: `backend/app/services/notifications/email.py` — `EmailChannel` class.
- New: `backend/app/services/notifications/deferred.py` — `DeferredChannel` wrapper.
- New: `backend/app/services/notifications/factory.py` — `build_default_notification_channels(session, queue)` helper.
- Edit: `backend/app/services/notifications/__init__.py` — export new helpers.
- Edit: `backend/app/services/events/conversion.py:208` — use factory + injected queue.
- Edit: `backend/app/services/payments/service.py:411` — same.
- Edit: `backend/app/services/settlements/service.py:732` — same.
- Edit: `backend/app/services/transfers/service.py:201-209` — same.
- Edit: `backend/app/services/cash_outs/service.py` — add `queue` param, enqueue calls in `create()` + `close()`, new `dispatch_bill_notifications`.
- Edit: `backend/app/routers/cash_outs.py` — inject `ArqQueue()`.
- Edit: `backend/app/routers/{events,payments,settlements,transfers}.py` — inject `ArqQueue()` where service constructors used.
- Edit: `backend/app/tasks/worker.py` — add `send_notification_job` + register in `WorkerSettings.functions`.
- Tests: `backend/tests/test_email_channel.py`, `backend/tests/test_deferred_channel.py`, `backend/tests/test_send_notification_job.py`; extend `backend/tests/test_cash_outs.py`.

## Handoff

→ `/ak:plan` for implementation plan
→ `/ak:cook` for execution
