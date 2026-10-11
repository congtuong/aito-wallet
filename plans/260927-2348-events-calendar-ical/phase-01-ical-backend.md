---
phase: 01
title: iCal backend — share_token + RFC-5545 endpoint
depends: []
estimated_effort: medium
---

## Outcome
Tenant-scoped iCal feed export endpoint + share-token rotation. No frontend changes.

## Scope
- Migration 018: add `tenants.share_token` (uuid, unique, indexed, server-side default `gen_random_uuid()`).
- `backend/app/services/events/ical.py` — `build_feed(events: list[Event]) -> bytes` uses `icalendar` lib to emit VCALENDAR with VEVENT rows for each event whose status ≠ `cancelled`.
- `backend/app/routers/ical.py` — `GET /api/tenants/{tenant_id}/events.ics?token={share_token}` (no auth dep; token validated against tenant.share_token); 401 on mismatch. `POST /api/tenants/{tenant_id}/share-token/rotate` (auth via `get_tenant_member`; admin only) returns `{share_token}`.
- `backend/app/main.py` — register router.
- `backend/tests/test_ical.py` — fixtures: tenant with 3 events (open / voting_closed / converted / cancelled). Tests:
  1. Returns 200 + `text/calendar` content-type for valid token.
  2. Cancelled events excluded.
  3. Invalid / missing token → 401.
  4. Response body parses via `icalendar.Calendar.from_string()` with expected VEVENT count + DTSTART/DTEND.
  5. SUMMARY = event title; LOCATION = event.location; DESCRIPTION = event.description; UID = event.id; DTSTAMP = current time.
  6. Rotate endpoint: old token rejected; new token accepted.
  7. Rotate by non-admin → 403.
  8. Empty tenant → empty VCALENDAR but valid.

## Files
- `backend/alembic/versions/018_add_tenant_share_token.py` — new.
- `backend/app/services/events/ical.py` — new.
- `backend/app/routers/ical.py` — new.
- `backend/app/main.py` — edit (register).
- `backend/tests/test_ical.py` — new.
- `backend/pyproject.toml` — add `icalendar>=6.0`.
- `backend/app/models/tenant.py` — edit (add `share_token` Mapped[uuid.UUID]).

## Implementation notes
- Use `gen_random_uuid()` in SQL for server-side default; SQLAlchemy default uses `uuid.uuid4` for python-side insert when column omitted.
- ICS body must end with `\r\n` (RFC-5545 §3.1).
- Escape commas, semicolons, newlines in SUMMARY/DESCRIPTION/LOCATION per RFC-5545 §3.3.11 (`icalendar` lib handles this).
- `Content-Type: text/calendar; charset=utf-8`.
- Endpoint does NOT need authentication on read path — token is the credential.

## Verification
```bash
cd backend
uv add icalendar
uv run alembic upgrade head
uv run pytest tests/test_ical.py -x --tb=short
uv run ruff check app/services/events/ical.py app/routers/ical.py
```

Live smoke after container restart:
```bash
docker compose restart backend
curl -fsS http://localhost:8000/api/tenants/<id>/events.ics?token=<share_token> | head -30
```

## Acceptance
- All 8 tests pass.
- Ruff clean on new files.
- Alembic 018 applies in container.
- Smoke curl returns valid ICS body.
