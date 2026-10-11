---
title: "Notification System — Email Channel + ARQ-deferred Slow Channels"
description: "Add email channel; defer telegram + email to ARQ workers via DeferredChannel wrapper; migrate all 5 dispatch sites to factory; wire bill create + cashout close to enqueue notifications."
status: pending
priority: P2
effort: 6h
branch: main
tags: [feature, backend, notifications, arq]
blockedBy: []
blocks: []
created: 2026-10-01
---

# Notification System Plan (Rev 2)

## Overview

Three structural changes to the notification system:

1. **New `EmailChannel`** — SMTP-based notification channel using `settings.SMTP_*` + `asyncio.to_thread`.
2. **`DeferredChannel` wrapper + factory** — wraps any slow channel to enqueue to ARQ instead of executing inline. Existing dispatch sites change one literal each.
3. **In-app inline; slow channels deferred** — only `InAppChannel` fires inline. `TelegramChannel` and `EmailChannel` run in ARQ worker. Applied uniformly across **all 5 dispatch sites** (`events/conversion`, `payments/service`, `settlements/service`, `transfers/service`, `cash_outs/service`).

**Bill/cashout feature** rides on top: `cash_outs/service.py` enqueues `send_bill_notification_job` on create + close; worker fires composite `[InApp]` inline (already in worker context) for the actual notification dispatch.

**Contract:** [`./contract.md`](./contract.md)

## Cross-Plan Dependencies

None.

## Phases

| Phase | Name | Status |
|-------|------|--------|
| 1 | [Notification Infra — Email + Deferred + Factory + Worker](./phase-01-email-channel.md) | Pending |
| 2 | [Migrate All Dispatch Sites + Add Bill Dispatch](./phase-02-cashout-dispatch.md) | Pending |
| 3 | [Tests + Verification](./phase-03-tests-validation.md) | Pending |

## Stack

- Backend: FastAPI + SQLAlchemy async + Postgres
- Notification infra: `backend/app/services/notifications/{protocols,composite,in_app,telegram}.py`
- ARQ infra: `backend/app/tasks/{queue.py,worker.py}`
- Reference patterns:
  - ARQ worker job: `backend/app/tasks/worker.py:12-49`
  - Queue injection at router: `backend/app/routers/transfers.py:35-38`
- SMTP config: `backend/app/config.py:22-28`
- Tests: `pytest` + `pytest-asyncio`; existing flat layout in `backend/tests/`

## Decisions

- Recipients: bill create → `paid_by`; bill close → all `CashOutLineSplit.member_id` (excluding `paid_by`).
- Missing SMTP → `logger.warning(...)` per send, no exception.
- Composite channel list (router): `[InAppChannel, DeferredChannel("telegram"), DeferredChannel("email")]`.
- Composite channel list (worker / re-fire context): `[InAppChannel]` only (`build_inline_only`).
- Sync SMTP wrapped via `asyncio.to_thread`.
- Single scalable worker job `send_notification_job` accepts `channel_name ∈ {"telegram", "email"}`.
- Enqueue failures (Redis down) → log error, never break primary transaction.

## New files (4)

- `backend/app/services/notifications/email.py` — `EmailChannel`
- `backend/app/services/notifications/deferred.py` — `DeferredChannel`
- `backend/app/services/notifications/factory.py` — `build_default_notification_channels`, `build_inline_only`

## Modified files (~10)

- 5 service sites: events/conversion, payments/service, settlements/service, transfers/service, cash_outs/service
- 5 routers: events, payments, settlements, transfers, cash_outs
- `backend/app/tasks/worker.py` — add 2 new jobs (`send_notification_job`, `send_bill_notification_job`)

## Handoff

→ `/ak:cook /media/congtuong/D/personal/badminton_management/plans/261001-1213-bill-cashout-notify/plan.md`
