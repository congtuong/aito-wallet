# Testing

Each service owns its command; the root has none.

| Suite | Command | Notes |
|---|---|---|
| backend unit/integration | `cd backend && uv run pytest` | offline SQLite suite (`pytest.ini` → `testpaths=tests`) |
| backend live stack | `cd backend && uv run pytest e2e -q` | needs `docker compose up` |
| frontend | `cd frontend && bun test` | JSDOM bootstrap in `setup-tests.ts` |
| frontend checks | `bun run lint`, `bunx tsc --noEmit`, `bun run build` | before shipping |
| MCP | `cd mcp && uv run pytest` | tool contracts and envelope |
| agents | `cd agents && uv run pytest` | routing, harness, AGUI |
| agent rules | `python scripts/run_harness.py check-rules` (in `agents/`) | skill prose vs MCP tool catalogue |
| agent scenarios | `scripts/run_harness.py run` | needs the dev stack |

## What to test when

- Money/ledger change → the owning service tests plus `tests/test_security_hardening.py`.
- Notification producer/worker → `tests/test_notification_*.py`; assert the
  queued channels, not just the message text.
- Event/RSVP → `tests/test_events.py`; assert status gates (open/closed),
  staff-only recording, and that a member's own vote is never overwritten.
- Frontend UI behaviour → a component test in the owning feature's
  `__tests__/`; verify the actual surface for flows that span pages.

## Testing email and notifications for real

The suites never send mail. When a change needs a real delivery, pick one of
these, in increasing blast radius.

### 1. Render only (safest)

Build the message with the production code and inspect it without SMTP:

```python
from uuid import uuid4

from courtpay.models.notification import Notification
from courtpay.services.notifications.dispatchers import (
    EmailDispatcher, NotificationContent,
)
from courtpay.services.notifications.actions.specs import ACTION_SPECS

tenant_id, event_id = uuid4(), uuid4()
notif = Notification(
    id=uuid4(), tenant_id=tenant_id, member_id=uuid4(),
    type="event_created",
    title="Sự kiện mới: Court night",
    message="Minh vừa tạo sự kiện Court night. Bấm để xem và điểm danh.",
    notif_metadata={"event_id": str(event_id), "event_status": "open"},
    is_read=False, delivery_status={},
)
content = NotificationContent.from_notification(
    notif, deep_link=f"https://app.example/t/{tenant_id}/share/events/{event_id}"
)
links = [
    (spec.label, spec.variant, f"https://app.example/act/demo-{spec.id}", spec.description)
    for spec in ACTION_SPECS[notif.type]
]
message = EmailDispatcher._build_message("you@example.com", "Tên", content, links)
print(message.get_body(preferencelist=("plain",)).get_content())
```

Run it from the repo root with `PYTHONPATH=backend backend/.venv/bin/python`
so `courtpay.config` reads the root `.env`.

### 2. Worker + loopback SMTP sink (no real recipient)

**Start a disposable PostgreSQL and an isolated Redis first.** The ARQ worker
is not an email-only process: the same cron also dispatches Telegram messages
and runs recurring expenses (which create cash-outs). Overriding SMTP while
pointing at a real database can message real chats and mutate real ledgers.

```bash
docker run --rm -d --name cp-test-db -p 5544:5432 \
  -e POSTGRES_USER=app -e POSTGRES_PASSWORD=test -e POSTGRES_DB=courtpay_test postgres:17
docker run --rm -d --name cp-test-redis -p 6389:6379 redis:7-alpine
```

Start a local sink on `127.0.0.1:2525` (any minimal SMTP server that writes
messages to disk). Give **both** the API and the worker the same isolated
environment:

```bash
DATABASE_URL=postgresql+asyncpg://app:test@127.0.0.1:5544/courtpay_test
REDIS_HOST=127.0.0.1 REDIS_PORT=6389
EMAIL_ENABLED=true                      # otherwise email is never queued
SMTP_HOST=127.0.0.1 SMTP_PORT=2525 SMTP_USE_TLS=false
SMTP_USERNAME= SMTP_PASSWORD=           # empty: no AUTH against the sink
```

Create the schema (`cd backend && uv run python scripts/setup_db.py`), start
uvicorn and `python -m arq courtpay.tasks.worker.WorkerSettings`, trigger a
producer, then assert the captured message and `notifications.delivery_status.<channel>.status
== "sent"`. This exercises the worker, leases and retries without touching a
mailbox, a chat, or a real ledger.

### 3. Real delivery to an address you control

Only for a manual demo:

- Use the `.env` SMTP settings (`SMTP_HOST/PORT/USERNAME/PASSWORD`,
  `EMAIL_ENABLED`, `EMAIL_FROM`); never hardcode credentials in a script or doc.
- Send with `send_email_blocking(message)` after `_build_message` — the same
  path the worker uses.
- Placeholder `/act/demo-...` links and fake UUIDs are inert by design; a real
  send mints tokens only when the notification row exists in the database.
- Delete the throwaway script afterwards; do not add a "send test mail" helper
  to the repo.

In all three, remember: an outbox row is **queued**, not delivered — check
`delivery_status` and the worker logs ([../domain/notifications.md](../domain/notifications.md),
[`troubleshooting.md`](troubleshooting.md)).

## Conventions

- The offline backend suite swaps Postgres-only types for SQLite; a
  Postgres-only assumption (locks, JSONB predicates, partial indexes) needs a
  live-stack or dedicated test.
- Notification producers/worker must assert the queued channel entries and the
  worker's sent/retry/dead-letter paths (`tests/test_notification_*.py`), not
  just message text.
- New tests must catch a consumer-visible bug: no tests of wiring, source text,
  or tautologies.
- Tests are deterministic and isolated; the offline suites must not need the
  network.
- The full-stack e2e suite seeds via direct Postgres writes and cleans up after
  itself.
