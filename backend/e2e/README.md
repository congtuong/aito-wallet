# Ghost portal — live-stack API e2e suite

End-to-end tests that drive the ghost portal over **real HTTP** against a
running dev stack. Every request goes through the API; nothing is mocked.
The rows a test needs are seeded directly into Postgres and deleted
afterwards, so the pre-existing dev data is left untouched.

## Run

```bash
cd backend && uv run pytest e2e -q
```

The suite is **not** part of the default run — `testpaths = ["tests"]`
keeps `uv run pytest -q` offline and CI-safe.

## Prerequisites

| Requirement | Notes |
|---|---|
| Dev stack running | `docker compose -f docker-compose.dev.yml -f docker-compose.e2e.yml up -d db redis backend worker` |
| API reachable | `GET /health` must answer `{"status":"ok"}` |
| Postgres reachable from the host | The e2e override publishes the DB on port `5436` |
| Verification codes visible in the logs | `EMAIL_LOG_CODES=true` (set by `docker-compose.e2e.yml`) makes the worker print `email-verification-code email=<email> code=<123456>` |
| `docker` CLI on `PATH` | Used to read the codes out of the container logs |

## Configuration

All endpoints are read from the environment, so the suite can be pointed
at another stack:

| Variable | Default |
|---|---|
| `E2E_BASE_URL` | `http://localhost:8000` |
| `E2E_DATABASE_URL` | `postgresql+asyncpg://app:password@localhost:5436/badminton` | # pragma: allowlist secret
| `E2E_COMPOSE_FILES` | `docker-compose.dev.yml:docker-compose.e2e.yml` |
| `E2E_COMPOSE_CWD` | the repository root |
| `E2E_CODE_LOG_TIMEOUT` | `30` seconds to wait for a verification code |

## Journeys

| Module | What it proves |
|---|---|
| `test_ghost_login_journey.py` | A PIN-only member logs in with the tenant's share token and gets a working member-scoped session: tokens are issued, `/api/auth/me` reports `is_ghost=true` with the right `member_id`/`tenant_id`, `/api/tenants` lists exactly the seeded tenant, `/api/tenants/{id}` resolves, the ghost refresh token is exchanged for a fresh access token that still works, and a member-scoped read (`/api/tenants/{id}/events`) succeeds. |
| `test_ghost_login_failures.py` | Failed logins are refused with the documented status codes: wrong PIN → `401 invalid_pin`, archived member → `403 archived`, member without a PIN → `400 pin_required`, foreign share token → `403 invalid_share_token`, and a wrong PIN with a foreign token still reports `401 invalid_pin` so the token state is not leaked. A member whose PIN was disabled → `423 locked`. |
| `test_register_join_journey.py` | Two-step registration: request a code, read it from the container logs, claim it with the tenant's share token → `200`, a `tenant_members` row exists for the new user in the DB, and `/api/tenants` with the new token lists the tenant. The second case proves a pre-seeded ghost member with the same phone number is **merged** (its row gets the new `user_id`, its PIN is cleared, no duplicate member row is created). |
| `test_pin_reset_journey.py` | An admin password login + `reset-pin` returns a new plaintext PIN, bumps the member's `auth_version`, invalidates the outstanding ghost token (`/api/auth/me` → `401 Member session invalidated`), and the new PIN opens a fresh session. |

## Rate limiting and lockout

The rate-limit window and the lockout counter live in the shared cache
(Redis), so they carry over between requests:

* `test_repeated_wrong_pins_are_rate_limited` — five wrong PINs answer
  `401 invalid_pin`, the sixth answers `429 rate_limited`.
* `test_ten_wrong_pins_from_one_client_stay_rate_limited` — ten wrong
  PINs from one client still end at `429`: the 15-minute limit is keyed
  per `(member, ip)` and the 24-hour lockout per member, so a single
  client trips the limit first. The `423 locked` state itself is covered
  by `test_locked_member_cannot_log_in` (a seeded disabled PIN) and by
  the offline service test that drives the attempts from distinct
  client addresses.

## Cleanup

Each test seeds a uniquely named tenant plus its rows and removes them
in fixture teardown (activity logs → notifications → members → users →
tenant). Rows created by the registration journey are linked to the
seeded tenant and are removed with it.
