# backend/e2e

## Overview

The live-stack end-to-end suite: tests that drive the ghost portal over
**real HTTP** against a running dev stack. Every request goes through the
API; nothing is mocked. The rows a test needs are seeded directly into
Postgres and deleted afterwards, so the pre-existing dev data is left
untouched.

This directory is deliberately **not** part of the default pytest run —
`pytest.ini` sets `testpaths = tests`, which keeps `uv run pytest -q`
offline and CI-safe. The suite is invoked explicitly with
`uv run pytest e2e -q`.

The human-maintained narrative guide for this suite lives in
[./README.md](./README.md); this file is the machine-oriented contract.

## Interface

### `conftest.py`

- `pytest_collection_modifyitems(items)` — tag every test in the suite with the `e2e` marker.
- `base_url` (session fixture) — the base URL of the live API.
- `api_client` (session fixture) — an `httpx.Client` pointed at the live API (15s timeout).
- `live_stack_is_up` (session, autouse) — fail fast, and clearly, when the dev stack is not running.
- `database` (session fixture) — a `LiveDatabase` handle for direct seeding and assertions.
- `seeder` (function fixture) — seed the rows for one test and remove them afterwards.
- `code_reader` (session fixture) — read the 6-digit email verification code out of the compose logs.
- `BACKEND_ROOT` — the backend directory, injected into `sys.path` so `courtpay` and `e2e` import cleanly.

### `support.py`

- `LiveDatabase` — direct async database access. Method: `run(...)`.
- `Seeder` — seeds and removes rows. Methods: `create_tenant(...)`, `add_ghost(...)`, `cleanup(...)`.
- `SeededTenant`, `SeededGhost` — the seeded-row value objects.
- `member_row(...)`, `count_members_for_user(...)`, `lock_member(...)`, `ghost_login_outcomes(...)` — the DB assertion helpers.
- `read_verification_code(email)` — read the verification code out of the compose logs.
- `compose_logs(...)` — the compose log helper the code reader uses.
- `BASE_URL`, `DATABASE_URL`, `COMPOSE_FILES`, `COMPOSE_CWD`, `CODE_LOG_TIMEOUT` — the environment-driven configuration.

### Test modules

| Module | What it proves |
|---|---|
| `test_ghost_login_journey.py` | A PIN-only member logs in with the tenant's share token and gets a working member-scoped session. |
| `test_ghost_login_failures.py` | Failed logins are refused with the documented status codes (`invalid_pin`, `archived`, `pin_required`, `invalid_share_token`, `rate_limited`, `locked`). |
| `test_register_join_journey.py` | Two-step registration joins the tenant via the share token, and a pre-seeded ghost member with the same phone is **merged** rather than duplicated. |
| `test_pin_reset_journey.py` | An admin PIN reset returns a new plaintext PIN, bumps `auth_version`, invalidates the outstanding ghost token, and the new PIN opens a fresh session. |
| `test_unified_link_journey.py` | The unified link journey: sign in by phone, a code from another tenant does not work, the group's guess budget holds across members, a member changes their own PIN, a legacy per-member link still signs in, and an unknown phone is rejected like a wrong PIN. |

## Invariants

- **The suite never mocks.** Every request travels over HTTP to the live
  stack; only the seeded rows are written directly to the database.
- **A misconfigured run fails loudly, never vacuously.** The
  `live_stack_is_up` fixture asserts `GET /health` answers `200` — it
  does not inspect the body — and calls `pytest.fail` when the stack is
  unreachable.
- **Every test cleans up after itself.** The `seeder` fixture removes the
  rows it created in teardown, including the rows the registration journey
  links to the seeded tenant.
- **The seeded tenant is uniquely named per test**, so concurrent runs
  cannot collide.
- **The rate-limit and lockout windows live in the shared cache (Redis)**,
  so they carry over between requests within a run — a test that trips the
  limit affects the next one, which is why the suite asserts the documented
  status codes rather than resetting the counters.
- **Verification codes are read from the container logs**, not from a
  mailbox: `EMAIL_LOG_CODES=true` makes the worker print
  `email-verification-code email=<email> code=<123456>`.

## Side Effects

- **Writes to the developer's Postgres database** (port `5436` in the e2e
  compose override) — inserts and then deletes tenants, users, members,
  notifications and activity rows.
- **Reads the Docker compose logs** to extract the verification codes
  (requires the `docker` CLI on `PATH`).
- Makes real HTTP calls to the running API (registration, ghost login,
  PIN reset, event reads).
- Never touches production: every endpoint is environment-configurable, so
  the suite can be pointed at another stack — but the defaults target the
  local dev stack.

## Verification

- Run: `cd backend && uv run pytest`
- Live-stack suite (needs the dev stack up): `cd backend && uv run pytest e2e -q`
