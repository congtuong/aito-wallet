# Phase 08 — Frontend Server-Side Search + Member Detail Page

## Overview

- Priority: P2
- Status: Pending
- Effort: 2d
- Depends on: —
- Parallel-safe with: 06, 07

Replace client-side name/phone filter with server-side search. Add dedicated `/members/{id}` detail page showing full member profile + activity history.

## Architecture

```
GET /api/tenants/{tid}/members?q=&role=&is_ghost=&archived=&page=&page_size=
  server-side: WHERE name ILIKE %q% OR phone ILIKE %q%
              AND role = ?
              AND (user_id IS NULL OR user_id IS NOT NULL)
              AND archived_at IS [NOT] NULL
  → MemberList{items, total, page, page_size}

MemberDetailPage /t/{tid}/members/{mid}
  - Header: avatar, name, role, ghost/linked badge
  - Tabs: [Profile] [Activity] [Transfers] [Events] [Settle]
  - Profile: name, phone, role, email, bank, joined_at, last_active
  - Activity: timeline from activity_log
  - Transfers: list (use transferApi)
  - Events: list (use eventApi)
  - Settle: per-counterparty debt breakdown
```

## Files

### Create
- `frontend/app/(app)/t/[tenantId]/members/[memberId]/page.tsx`
- `frontend/components/members/MemberDetailHeader.tsx`
- `frontend/components/members/MemberDetailTabs.tsx`
- `frontend/components/members/MemberActivityTimeline.tsx`

### Modify
- `frontend/lib/api.ts` — extend `list` with new params; add `memberApi.getById`
- `frontend/app/(app)/t/[tenantId]/members/page.tsx` — debounced server search (300ms)
- `frontend/components/members/MembersListView.tsx` — click row navigates to detail
- `backend/app/routers/members.py` — accept new query params

## Implementation Steps

1. Backend: extend `list` endpoint with `q`, `role`, `is_ghost`, `archived`. SQL `ILIKE` for fuzzy match.
2. Backend: index `tenant_members(tenant_id, archived_at)`, partial index on phone.
3. Frontend: replace client filter with debounced server search via `useQuery`.
4. Frontend: row click → navigate to `/t/{tid}/members/{mid}`.
5. Detail page: 4 tabs with lazy-loaded data.
6. Activity timeline renders `activity_log` entries.
7. Tests:
   - Search latency <300ms for 5k members
   - Detail page loads <500ms
   - Tab switching instant

## Todo

- [ ] Backend: extend list endpoint
- [ ] Backend: add indexes
- [ ] Frontend: debounced search
- [ ] Detail page route
- [ ] Detail page components
- [ ] Tests

## Success Criteria

- Search 5k members returns in <300ms.
- Detail page shows name, phone, role, activity timeline, transfers, events, settle.
- Filter chips (Phase 05) work with server-side filter.
- Lint + typecheck clean.

## Risk

| Risk | Mitigation |
|---|---|
| Search latency spikes on large tenants | Add `idx_tenant_members_phone`, `idx_tenant_members_name_trgm` (pg_trgm) |
| Detail page N+1 on transfers | Single endpoint returns transfers list with member info joined |
| Activity log grows unbounded | Add `idx_activity_log_member_id_created_at` |

## Security

- Detail page = admin or self only.
- Bank info masked unless admin or self.