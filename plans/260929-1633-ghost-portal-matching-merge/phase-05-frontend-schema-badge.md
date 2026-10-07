# Phase 05 — Frontend Schema + Ghost Badge + Linked Indicator

## Overview

- Priority: P1
- Status: Pending
- Effort: 1d
- Depends on: 03 (MemberResponse shape)
- Blocks: 06, 07, 08

Surface ghost vs linked-user state in the UI. Add `user_id`, `is_ghost`, `archived_at` to `MemberResponse` type. Render ghost badge + linked-username pill on every member row.

## Architecture

```
MemberResponse (frontend types)
  +user_id: string | null
  +is_ghost: boolean   -- computed: user_id === null
  +linked_user: {
      id: string,
      name: string,
      email: string | null,
      avatar_url: string | null
    } | null
  +archived_at: string | null

MemberRow visual:
  [Avatar] Name           [role badge] [ghost badge 👻 OR linked-pill 🔗]
          Phone | Balance | Last active
```

Search filter chips: `All` | `Members` | `Ghosts` | `Linked` | `Archived`.

## Files

### Modify
- `frontend/types/member.ts` (or wherever MemberResponse lives)
- `frontend/components/members/MemberRow.tsx` — render badges
- `frontend/components/members/MemberListToolbar.tsx` — add filter chips
- `frontend/app/(app)/t/[tenantId]/members/page.tsx` — wire filters
- `frontend/lib/api.ts` — ensure response types match

## Implementation Steps

1. Update backend `MemberResponse` schema (additive — `user_id`, `linked_user`, `archived_at`).
2. Update frontend TypeScript types.
3. Build `GhostBadge` component: shows 👻 if `is_ghost`, with tooltip "Ghost member — not yet linked to a user account."
4. Build `LinkedUserPill` component: shows 🔗 + linked user name when `linked_user` present.
6. Modify `MemberRow` to render both.
7. Add filter chips to `MemberListToolbar` — query params `?filter=ghost|linked|archived`.
8. Update server-side list query (Phase 08) to honor `filter` param.

## Todo

- [ ] Backend: extend MemberResponse
- [ ] Frontend: extend types
- [ ] Build GhostBadge
- [ ] Build LinkedUserPill
- [ ] Update MemberRow
- [ ] Add filter chips

## Success Criteria

- Member row shows ghost badge in <100ms render.
- Filter `?filter=ghost` returns only ghosts.
- Type check passes.
- Lint clean.

## Risk

| Risk | Mitigation |
|---|---|
| Backend MemberResponse shape breaks consumers | Additive only; default fields populated |
| Badge emoji renders inconsistently | Use Lucide `UserX` / `Link` icons, not emoji |
| Filter chip state lost on refresh | URL query param, persistent |

## Security

None — read-only display change.