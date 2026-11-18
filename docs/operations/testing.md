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
