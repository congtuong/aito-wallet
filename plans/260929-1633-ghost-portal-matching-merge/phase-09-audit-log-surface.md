# Phase 09 — Activity Log + Audit Surface

## Overview

- Priority: P1
- Status: Pending
- Effort: 1d
- Depends on: 03

Every ghost-related mutation writes an audit entry. Admin-only feed page lists all entries with filter + search.

## Architecture

```
Events written:
  member.archived       {member_id, actor_id, reason}
  member.restored       {member_id, actor_id}
  member.merged         {survivor_id, absorbed_id, actor_id, reassigned_counts}
  member.unmerged       {audit_id, actor_id}
  ghost.linked          {user_id, member_id, tenant_id}
  ghost.unlinked        {user_id, member_id, tenant_id}
  pin.changed           {member_id, actor_id}
  pin.reset             {member_id, actor_id}
  share_token.rotated   {tenant_id, actor_id}

GET /api/tenants/{tid}/activity?event=&actor=&from=&to=&page=
  → ActivityFeed{items: [...], total, page}
```

## Files

### Create
- `frontend/app/(app)/t/[tenantId]/activity/page.tsx`
- `frontend/components/activity/ActivityFeed.tsx`
- `frontend/components/activity/ActivityEntry.tsx`
- `frontend/lib/api.ts` — `activityApi.list`

### Modify
- `backend/app/services/activity_log.py` — extend writer functions for each event
- All routers/services that mutate members/ghost/share-token — add audit write

## Implementation Steps

1. Add `write_activity(db, tenant_id, actor_id, event, payload)` helper in `activity_log.py`.
2. Wire audit writes in:
   - `MemberService.remove` (Phase 02) → `member.archived`
   - `MemberService.restore` (Phase 02) → `member.restored`
   - `merge_service.execute` (Phase 03) → `member.merged`
   - `merge_service.undo` (Phase 03) → `member.unmerged`
   - `auto_link_ghost` (Phase 03) → `ghost.linked` per match
   - `routers/ghost.py::change_pin` (Phase 04) → `pin.changed`
   - `routers/members.py::reset_pin` (existing) → `pin.reset`
   - `routers/tenants.py::rotate_share_token` (existing) → `share_token.rotated`
3. New endpoint `GET /api/tenants/{tid}/activity` with filters.
4. Frontend feed page with infinite scroll + filter sidebar.

## Todo

- [ ] write_activity helper
- [ ] Wire audit writes in 6 mutation paths
- [ ] Backend list endpoint
- [ ] Frontend feed page
- [ ] ActivityEntry component

## Success Criteria

- Every member/ghost mutation produces exactly 1 audit row.
- Feed page renders <500ms for 1k entries (paginated).
- Filter by event type + actor + date range works.
- Audit rows immutable (no UPDATE/DELETE endpoints).

## Risk

| Risk | Mitigation |
|---|---|
| Activity log grows huge | Index on (tenant_id, created_at DESC); partition by month future |
| Audit writes slow hot paths | Fire-and-forget background task; failure logged but not blocking |

## Security

- Activity feed = admin or owner only.
- Audit rows write-only (no DELETE endpoint).