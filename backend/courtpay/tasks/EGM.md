# courtpay/tasks

## Overview

The background-execution surface: the ARQ worker configuration, the task
queue abstraction that keeps the business services independent of the broker
library, and the long-running recurring-expense runner.

## Interface

### `queue.py`

- `TaskQueue` — abstract `Protocol` isolating business services from the broker library. Method: `enqueue(...)`.
- `ArqQueue` — the concrete `TaskQueue` backed by ARQ and Redis.

### `worker.py`

- `WorkerSettings` — the configuration class read by the ARQ CLI execution context.
  - `functions = [send_verification_email_job]` — enqueued by application code.
  - `cron_jobs` — `process_notification_outbox` (every 5 seconds, up to 100 rows per tick), `process_recurring_expenses` (hourly, on the hour), and `cleanup_unverified_users` (daily at 01:00).
  - `redis_settings` — built from `settings.REDIS_HOST` / `settings.REDIS_PORT`.

### `recurring_runner.py`

- `process_recurring_expenses(ctx)` — the ARQ cron entry point; runs one
  `run_all_due()` batch. Each due item executes in its own savepoint, so a
  failure (for example an impossible date) rolls back that item and leaves
  nothing persisted.

## Invariants

- **Two scheduling surfaces coexist on one worker.** Crons run periodically;
  functions are enqueued by request handlers. The verification email is a
  *function* (enqueued on demand); the outbox drain and the unverified-user
  cleanup are *crons*.
- **The outbox cron runs every 5 seconds** and processes at most 100 rows
  per tick, so a backlog drains over several ticks rather than in one
  blocking sweep.
- **The cleanup cron runs daily at 01:00 UTC** and hard-deletes unverified
  rows older than 24h. Verified rows are never touched.
- **The broker is abstracted.** Business services depend on the
  `TaskQueue` protocol, not on ARQ, so the broker can be swapped without
  touching the domain code.
- **The recurring runner sleeps an hour between cycles** — it is a
  long-running loop, not a per-tick cron.

## Side Effects

- Connects to Redis (the ARQ broker) on startup and continuously.
- The notification cron drains pending `notifications` rows and dispatches
  them over Telegram and SMTP.
- The cleanup cron deletes rows from `users`.
- The recurring runner creates real `CashOut` rows (with line items,
  splits and settlement transfers) for every due recurring template, and
  advances each template's `next_run`.

## Verification

- Run: `cd backend && uv run pytest`
