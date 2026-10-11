# Phase 07 — Frontend Archive UI + Restore

## Overview

- Priority: P2
- Status: Pending
- Effort: 1d
- Depends on: 02

List archived members, restore one. Side-panel accessible from main members page.

## Architecture

```
MembersListView
  + [View archived] button → opens side-panel

ArchiveSidePanel (slide-over from right)
  - Header: "Archived members"
  - Search box (client-side, name only)
  - Table: name | archived_at | archived_reason | [Restore] [View history]
  - Pagination: 50/page
  - Restore: confirm dialog → memberApi.restore(id) → optimistic remove from list + toast "Restored"
```

## Files

### Create
- `frontend/app/(app)/t/[tenantId]/members/archive/page.tsx` — full-page route (deep-linkable)
- `frontend/components/members/ArchiveSidePanel.tsx`
- `frontend/components/members/RestoreMemberDialog.tsx`

### Modify
- `frontend/lib/api.ts` — `memberApi.listArchived(tenantId, params)`, `memberApi.restore(id)`
- `frontend/components/members/MembersListView.tsx` — add "View archived" button

## Implementation Steps

1. New page `/t/{tid}/members/archive` with table + search + pagination.
2. New side-panel version for inline view.
3. Restore dialog: shows member name, asks "Restore this member? All history will be available again."
4. Wire `memberApi.restore` mutation; on success, remove from list + show toast.
5. If restore fails (phone collision): show error with "Edit phone first" hint.
6. Empty state: "No archived members."

## Todo

- [ ] Add archive page
- [ ] Add ArchiveSidePanel
- [ ] Add RestoreMemberDialog
- [ ] Wire API mutations
- [ ] Empty state
- [ ] Tests

## Success Criteria

- Archive page lists all soft-deleted members.
- Restore succeeds; member appears in main list within 1s.
- Restore with phone collision → clear error message.
- Side-panel + full-page route both work.
- Lint clean.

## Risk

| Risk | Mitigation |
|---|---|
| Restoring many members slow | Bulk-restore endpoint deferred; 1-by-1 only |
| Archived member's ghost user still active | Show warning if `linked_user` exists |

## Security

- Archive list + restore = admin-only (frontend guard + backend re-check).