# Phase 02 — Soft-Delete + FK Strategy

## Overview

- Priority: P1
- Status: Pending
- Effort: 2d
- Depends on: —
- Parallel-safe with: 01, 04

Member delete becomes soft-delete via `archived_at`. FKs on transfer / event / event_vote / cash_out / settlement / notification set to `ON DELETE SET NULL` so delete never raises `IntegrityError`. Archive list + restore endpoint.

## Architecture

```
tenant_members
  +archived_at: datetime | None
  +archived_reason: str | None  -- "merged_into:{id}" | "user_requested" | ...

transfers
  FK from/to_member_id       ON DELETE SET NULL  (was: no action)
  FK created_by              ON DELETE SET NULL

events
  FK created_by_member_id    ON DELETE SET NULL
  FK host_paid_by_member_id  ON DELETE SET NULL

event_votes
  FK voter_member_id         ON DELETE SET NULL  (was: keep, voting history)
  FK voter_user_id           ON DELETE SET NULL  (was: no action)

cash_outs
  FK payer_id                ON DELETE SET NULL
  participants[].member_id   (JSONB; manual reassign or null)

settlements
  FK from/to_member_id       ON DELETE SET NULL

notifications
  FK target_member_id        ON DELETE SET NULL

activity_log
  FK member_id               ON DELETE SET NULL
```

## Files

### Create
- `backend/alembic/versions/20260929_archived_at_and_fk_set_null.py` — single migration
- `backend/app/routers/member_archive.py` — `/api/tenants/{tid}/members/archived` + `/restore`
- `backend/tests/test_member_soft_delete.py`

### Modify
- `backend/app/models/tenant_member.py` — add `archived_at`, `archived_reason`
- `backend/app/models/transfer.py` — FK `ondelete="SET NULL"`
- `backend/app/models/event.py` — FK `ondelete="SET NULL"`
- `backend/app/models/event_vote.py` — FK `ondelete="SET NULL"`
- `backend/app/models/cash_out.py` — FK + JSONB participants handling
- `backend/app/models/settlement.py` — FK
- `backend/app/models/notification.py` — FK
- `backend/app/models/activity_log.py` — FK
- `backend/app/services/members/service.py:77` — replace `session.delete` with `archived_at = now()`
- `backend/app/routers/members.py` — list endpoint filters `archived_at IS NULL`; new restore endpoint
- All list endpoints — add `.where(Member.archived_at.is_(None))`

## Implementation Steps

1. Add columns to `TenantMember`: `archived_at: datetime | None`, `archived_reason: str | None`.
2. Generate Alembic migration: add columns + alter FKs to `ON DELETE SET NULL`.
3. Verify migration up + down on local DB.
4. Modify `MemberService.remove` → set `archived_at = utcnow()`, write `activity_log` entry.
5. Add `MemberQuery` helper: `MemberQuery.active()` scope; apply to all list endpoints.
6. New router `routers/member_archive.py`:
   - `GET /api/tenants/{tid}/members/archived` — admin only
   - `POST /api/tenants/{tid}/members/{mid}/restore` — admin only, clears `archived_at`
7. Update `lib/api.ts` later (Phase 07) — backend-only this phase.

## Todo

- [ ] Add columns to TenantMember model
- [ ] Generate + verify migration
- [ ] Update MemberService.remove
- [ ] Add MemberQuery.active helper
- [ ] Apply scope to all list endpoints
- [ ] Add archive list + restore endpoints
- [ ] Write tests

## Success Criteria

- `DELETE /api/tenants/{tid}/members/{mid}` on member with 50 transfers → 204, no `IntegrityError`.
- After delete, `GET /api/tenants/{tid}/members` excludes archived.
- `GET /api/tenants/{tid}/members/archived` returns it.
- `POST /api/tenants/{tid}/members/{mid}/restore` brings it back.
- Activity log entries written on archive + restore.
- All existing member tests still pass.

## Risk

| Risk | Mitigation |
|---|---|
| Existing code assumes `archived_at IS NULL` is implicit | Helper scope `.active()`; lint reminder |
| Migration breaks prod if prod has data | Prod empty per user; safe to alter |
| `cash_outs.participants` JSONB FK not enforceable | Service-layer pre-step deletes participant keys pointing at archived member |
| Restore resurrects member whose phone now collides | Restore refuses if phone collision; admin must rename first |

## Security

- Archive list + restore = admin-only. Tenant owner / admin role check.
- Restore writes `activity_log` entry with `actor_id`, `reason`.