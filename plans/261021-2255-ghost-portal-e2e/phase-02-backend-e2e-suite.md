---
title: "Phase 02 — Backend e2e suite (four journeys)"
phase: 02
status: done
depends_on: [phase-01]
---

# Phase 02 — Backend e2e suite

## Goal
Four journeys proven over real HTTP against the dev stack.

## Journeys
| # | Journey | Assertions |
|---|---------|-----------|
| 1 | Ghost PIN login → member-scoped session | 200 + tokens; `/api/auth/me` → `is_ghost=true`, `member_id`, `tenant_id`; `/api/tenants` → own tenant only; `/api/tenants/{id}` → 200; `/api/auth/refresh` → 200 (used to crash) and the new token still works; a member-scoped read endpoint → 200 |
| 2 | Wrong PIN → lockout | 401 `invalid_pin`; 5 wrong → 429 `rate_limited`; 10 wrong → 423 `locked`; archived → 403; no PIN → 400; foreign share token + right PIN → 403 `invalid_share_token`; wrong PIN + foreign token → 401 (no token-state leak) |
| 3 | Register with `share_token` | send-code → code from container log → `register/verify-code` → 200; `tenant_members` row exists; `/api/tenants` lists the tenant; a ghost with the same phone gets `user_id` set (merge) |
| 4 | Admin reset PIN invalidates the session | reset returns a new plaintext PIN; the outstanding ghost token → 401 "Member session invalidated"; login with the new PIN → 200 |

## Files
- `backend/e2e/conftest.py` — api client, seeded fixtures, log-code reader.
- `backend/e2e/test_ghost_login_journey.py` — journeys 1 + 2.
- `backend/e2e/test_register_join_journey.py` — journey 3.
- `backend/e2e/test_pin_reset_journey.py` — journey 4.
- `backend/e2e/README.md` — run command and what each journey proves.

## Constraints
- No mocks: every assertion is a real HTTP round trip.
- `testpaths = ["tests"]` in `backend/pyproject.toml` keeps the default
  `uv run pytest` run offline and CI-safe; the e2e suite runs only when
  asked for by path.
- Each test seeds its own tenant/users/members and tears them down.

## Validation
```bash
cd backend && uv run pytest e2e -q
```

## Result
`uv run pytest e2e -q` → **12 passed**. The default run (`uv run pytest -q`)
does not collect `e2e/`.

Two cases that the first run had to mark `xfail` now pass, because the
route hands the service the shared cache (Redis) — the rate-limit window
and the lockout counter now carry over between requests. The 24-hour
lockout is still not reachable from a single HTTP client: the 15-minute
limit is keyed per `(member, ip)` and trips first. The `423 locked` state
is covered by a seeded disabled PIN and by the offline service test.

## Risk
- Journey 3 depends on the container log carrying the code; the reader polls
  for up to 30s.
