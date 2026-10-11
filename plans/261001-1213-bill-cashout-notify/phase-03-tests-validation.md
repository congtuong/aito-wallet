# Phase 03: Tests + Verification

## Overview

- **Priority:** P2
- **Status:** Pending
- **Description:** Tests for new infra (`EmailChannel`, `DeferredChannel`, factory, `send_notification_job`, `send_bill_notification_job`), plus extension of all 5 service-site tests, plus full suite + lint.

## Context Links

- Existing tests: `backend/tests/test_composite_notifications.py`, `backend/tests/test_cash_outs.py`, `backend/tests/test_arq_queue.py`.
- pytest config: `backend/pyproject.toml:36-40`, `backend/pytest.ini`.
- Test command: `cd backend && pytest -v`.

## Key Insights

- `EmailChannel` tests must patch `app.services.notifications.email.settings` and `smtplib.SMTP`.
- `DeferredChannel` tests must mock `TaskQueue` Protocol.
- Factory tests inspect `composite.channels` list to assert channel types + `channel_name`.
- `send_notification_job` test must mock `async_session()` + `TelegramChannel` / `EmailChannel`.
- Existing service-site tests likely mock `InAppChannel` directly — update to mock at `build_default_notification_channels` level (return a `MagicMock` composite).

## Requirements

### Functional — `EmailChannel` tests (7)

- Returns `None` + warn when `EMAIL_ENABLED=False`.
- Returns `None` + warn when `SMTP_HOST=None`.
- Returns `None` + warn when member missing.
- Returns `None` + warn when user has no email.
- Calls `_send_sync` with correct `EmailMessage` (subject, from, to, body fragments).
- Returns `None` + error log when `_send_sync` raises.
- `isinstance(EmailChannel(session), NotificationChannel)` is True.

### Functional — `DeferredChannel` tests (4)

- `send()` enqueues with `channel_name="telegram"` and all kwargs (UUIDs → str).
- `send()` enqueues with `channel_name="email"`.
- `send()` returns `None` always.
- `send()` swallows enqueue exceptions (logged error).

### Functional — Factory tests (3)

- `build_default_notification_channels(session, queue)` returns composite with `[InAppChannel, DeferredChannel("telegram"), DeferredChannel("email")]`.
- `build_inline_only(session)` returns composite with `[InAppChannel]` only.
- Re-exported from `app.services.notifications`.

### Functional — Worker job tests (5)

- `send_notification_job("telegram", ...)` opens fresh session, constructs `TelegramChannel`, calls send.
- `send_notification_job("email", ...)` opens fresh session, constructs `EmailChannel`, calls send.
- `send_notification_job("unknown", ...)` raises `ValueError`.
- Job re-raises channel exceptions (ARQ retry).
- Job commits session on success.

- `send_bill_notification_job(tenant_id, cash_out_id, "created")` opens session, calls `CashOutService.dispatch_bill_notifications(tenant_id, cash_out_id, "created")`, commits.
- `send_bill_notification_job(..., "closed")` calls with "closed".
- Job re-raises exceptions.

### Functional — Cash-out service tests (extend `test_cash_outs.py`)

- `create()` with mock queue enqueues `"send_bill_notification_job"` with `event="created"`.
- `close()` with mock queue enqueues with `event="closed"`.
- `create()` with `queue=None` does NOT enqueue (backward compat).
- `dispatch_bill_notifications(event="created")` fires 1 in-app row, uses `build_inline_only` (mock composite).
- `dispatch_bill_notifications(event="closed")` fires N in-app rows (participants minus paid_by) with correct `share_amount`.
- `dispatch_bill_notifications` warns + returns when cash-out not found.

### Functional — Existing dispatch site smoke tests

- For each of `events/conversion`, `payments/service`, `settlements/service`, `transfers/service`:
  - Assert the service constructs `build_default_notification_channels(self.session, self.queue)` when called.
  - Existing behavior tests pass unchanged (in-app row still inserted immediately).

### Non-Functional

- No new pip packages.
- All tests use existing fixtures.

## Architecture

```
backend/tests/
├── test_email_channel.py                  [NEW]
├── test_deferred_channel.py               [NEW]
├── test_notification_factory.py           [NEW]
├── test_send_notification_job.py          [NEW]
├── test_send_bill_notification_job.py     [NEW]
├── test_cash_outs.py                      [EXTEND]
└── (other dispatch site tests)            [EXTEND minimally]
```

## Related Code Files

- **Create:** `backend/tests/test_email_channel.py`
- **Create:** `backend/tests/test_deferred_channel.py`
- **Create:** `backend/tests/test_notification_factory.py`
- **Create:** `backend/tests/test_send_notification_job.py`
- **Create:** `backend/tests/test_send_bill_notification_job.py`
- **Modify:** `backend/tests/test_cash_outs.py`
- **Modify (minimal):** `backend/tests/test_payments.py`, `backend/tests/test_settlements.py`, `backend/tests/test_transfers.py`, `backend/tests/test_events.py` — adjust mocks to factory level.

## Implementation Steps

1. Create `test_email_channel.py` — 7 tests.
2. Create `test_deferred_channel.py` — 4 tests with `mock_queue = AsyncMock(spec=TaskQueue)`.
3. Create `test_notification_factory.py` — 3 tests inspecting `composite.channels`.
4. Create `test_send_notification_job.py` — 5 tests patching `async_session`, `TelegramChannel`, `EmailChannel`.
5. Create `test_send_bill_notification_job.py` — 3 tests patching `async_session` + `CashOutService`.
6. Extend `test_cash_outs.py` — 6 tests for queue injection + dispatch method.
7. Audit existing dispatch site tests for mocks that hardcode `InAppChannel(...)` — replace with factory mocks.
8. Run scoped: `cd backend && pytest tests/test_email_channel.py tests/test_deferred_channel.py tests/test_notification_factory.py tests/test_send_notification_job.py tests/test_send_bill_notification_job.py tests/test_cash_outs.py -v`.
9. Run full: `cd backend && pytest -q`.
10. Lint: `cd backend && ruff check app tests`.

## Todo List

- [ ] Write 5 new test files
- [ ] Extend `test_cash_outs.py`
- [ ] Audit + adjust 4 existing dispatch-site test files
- [ ] Run scoped pytest → green
- [ ] Run full pytest → no regression
- [ ] Run ruff → clean

## Success Criteria

- All new tests pass.
- Full backend suite passes.
- Lint clean.

## Risk Assessment

- **Existing test mock churn:** updating 4 dispatch-site tests to mock at factory level may surface pre-existing test issues. Mitigate by running scoped tests first.
- **Worker tests async complexity:** `async_session()` context manager mocking — reference `test_arq_queue.py` patterns.
- **Test runtime increase:** new tests are mostly mocked; no real DB or SMTP.

## Security Considerations

- No PII in test fixtures.
- No SMTP credentials.

## Next Steps

- Manual smoke test via docker-compose.
- Git commit (atomic per project rule).
- Update CHANGELOG.
