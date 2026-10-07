---
phase: 03
title: Backend routers (auth + ghost) + pytest coverage
depends_on:
  - phase-02-backend-services
files_added:
  - backend/app/routers/events.py
  - backend/app/routers/ghost_events.py
  - backend/tests/test_events.py
  - backend/tests/test_ghost_events.py
files_edited:
  - backend/app/main.py
---

# Phase 03 — Backend routers + tests

## Goal

Wire both routers into FastAPI, register them in `main.py`, and add pytest coverage for the full event lifecycle.

## File-by-file

### `backend/app/routers/events.py` (NEW)

Prefix: `/api/tenants/{tenant_id}/events`. Tags: `["events"]`.

Endpoints:

| Method | Path | Service call | Notes |
|---|---|---|---|
| POST | `/` | `EventService.create` | 201 |
| GET | `/` | `EventService.list` | query: `status`, `page`, `page_size` |
| GET | `/{event_id}` | `EventService.get_for_member` | 404 if not found |
| PATCH | `/{event_id}` | `EventService.update` | host/admin only |
| DELETE | `/{event_id}` | `EventService.delete` | 204 |
| POST | `/{event_id}/close-voting` | `EventService.close_voting` | host only |
| POST | `/{event_id}/vote` | `votes.cast_vote(kind="member")` | 201 |
| DELETE | `/{event_id}/vote` | `votes.retract_vote` | 204 |
| POST | `/{event_id}/convert` | `conversion.convert_to_cash_out` | host only, 200 |

All routes use `Depends(get_tenant_member)` to enforce tenant membership (reuses ghost-token-aware logic in `backend/app/shared/dependencies.py`).

Response models: `EventCreate` → 201, others → `EventDetailResponse` or `EventListResponse` per Pydantic schema.

### `backend/app/routers/ghost_events.py` (NEW)

Prefix: `/api/ghost/events`. Tags: `["ghost-events"]`.

Endpoints:

| Method | Path | Service call | Notes |
|---|---|---|---|
| GET | `/{event_id}` | returns `EventPublicView` | tenant_id from JWT |
| POST | `/{event_id}/vote` | `votes.cast_vote(kind="ghost")` | 201 |
| DELETE | `/{event_id}/vote` | `votes.retract_vote` | 204 |

Auth: `Depends(get_tenant_member)` (handles ghost JWT — `role="ghost"`).

**Tenant scoping**: `event_id` is in URL but tenant_id comes from JWT member's `tenant_id`. The service must load the event, assert `event.tenant_id == member.tenant_id`, else 404 (don't leak existence across tenants).

### `backend/app/main.py` (EDIT)

Add two `include_router` calls next to the existing `cash_outs.router` line:

```python
from app.routers import events, ghost_events
...
app.include_router(events.router)
app.include_router(ghost_events.router)
```

### `backend/tests/test_events.py` (NEW)

Use existing pytest fixtures from `backend/tests/conftest.py` (test DB session, member factories, tenant factory). Cover:

1. `test_create_event` — auth member creates → 201 → row exists with `status='open'`.
2. `test_list_events_paginates` — create 5 → list with `page_size=2` → 3 pages.
3. `test_get_event_includes_votes` — create + 2 votes → GET returns `vote_count=2`, `votes=[...]`.
4. `test_non_host_cannot_close_voting` — 403.
5. `test_close_voting_changes_status` — close → status flips to `voting_closed`, `voting_closed_at` set.
6. `test_vote_idempotent` — vote twice → still 1 row, returns same vote.
7. `test_retract_vote` — vote → retract → 0 rows.
8. `test_vote_after_close_returns_409` — close → vote → 409.
9. `test_convert_with_equal_split` — host closes, converts with `split_type='equal', total_amount=300_000`, 3 voters → CashOut created with `total_amount=300_000`, 2 Transfer rows (non-host voters → host).
10. `test_convert_with_host_pays_all` — converts with `split_type='host_pays_all'` → CashOut created, **0 Transfer rows**.
11. `test_convert_with_custom_split_sum_mismatch` — 422 with diff.
12. `test_delete_converted_event_returns_409`.
13. `test_non_host_cannot_delete_event` — 403.

Use `app.services.cash_outs.service.CashOutService.create` mock for tests that assert transfer generation, OR rely on real flow with `seed_test_data` fixture. Inspect existing tests like `tests/test_cash_outs.py` to match style.

### `backend/tests/test_ghost_events.py` (NEW)

Cover:

1. `test_ghost_can_vote` — set member pin → POST `/api/ghost/verify` → JWT → POST `/api/ghost/events/{id}/vote` → 201, vote has `voter_kind='ghost'`.
2. `test_ghost_vote_idempotent` — double POST returns same row.
3. `test_ghost_get_event_view` — GET `/api/ghost/events/{id}` returns `EventPublicView` with `my_vote` populated.
4. `test_ghost_cannot_vote_after_close` — 409.
5. `test_ghost_cross_tenant_blocked` — set up two tenants; ghost JWT for tenant A cannot view event from tenant B (404).

## Acceptance

- [ ] `cd backend && pytest tests/test_events.py -x --tb=short` exits 0
- [ ] `cd backend && pytest tests/test_ghost_events.py -x --tb=short` exits 0
- [ ] `cd backend && pytest -x --tb=short` exits 0 (no regressions)
- [ ] `cd backend && ruff check .` exits 0
- [ ] `docker compose up -d backend` — container stays up; `curl /health` → 200
