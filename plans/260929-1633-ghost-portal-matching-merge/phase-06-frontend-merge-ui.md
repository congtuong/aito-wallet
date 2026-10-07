# Phase 06 — Frontend Merge Dialog

## Overview

- Priority: P1
- Status: Pending
- Effort: 2d
- Depends on: 03, 05

Two-step merge UI: select 2 members via checkbox → pick survivor → preview → confirm. Toast with audit ID + undo link within 24h.

## Architecture

```
MembersListView
  + [ ] checkbox per row
  + [Merge Selected] action (enabled when 2 selected)

MergeMemberDialog
  Step 1: Pick survivor (radio)
  Step 2: Preview
    - Spinner + memberApi.mergePreview(survivorId, absorbedId)
    - Render counts table
  Step 3: Confirm
    - Button → memberApi.merge(survivorId, absorbedId)
    - Toast: "Merged. Undo available for 24h."
    - On undo click → memberApi.undoMerge(auditId)
```

## Files

### Create
- `frontend/components/members/MergeMemberDialog.tsx`
- `frontend/components/members/MergePreviewCard.tsx`
- `frontend/app/(app)/t/[tenantId]/members/page.tsx` — wire checkbox + dialog
- `frontend/components/members/__tests__/MergeMemberDialog.test.tsx`

### Modify
- `frontend/lib/api.ts` — `memberApi.mergePreview`, `memberApi.merge`, `memberApi.undoMerge`
- `frontend/components/ui/toast.tsx` — support action button

## Implementation Steps

1. Add `MergeMemberDialog` shadcn-style component with 3-step wizard.
2. Add `MergePreviewCard` showing: absorbed counts per table, balance delta, ghost-link warning, list of warnings (e.g. "absorbed has active PIN; survivor does not — survivor inherits").
3. Checkbox column on `MembersListView`. Disabled if !=2 selected.
4. Wire `memberApi.mergePreview` / `memberApi.merge` / `memberApi.undoMerge` with React Query mutations.
5. On success: refresh list, show toast with "Undo" action button (24h window).
6. Optimistic update: hide absorbed row immediately, restore on undo.
7. Write component tests:
   - 3-step flow renders correctly
   - Merge button disabled until survivor picked
   - Preview loading state
   - Error states (preview fail, merge fail, 409 conflict)

## Todo

- [ ] Add MergeMemberDialog
- [ ] Add MergePreviewCard
- [ ] Checkbox column on list view
- [ ] Wire API mutations
- [ ] Toast with undo
- [ ] Tests

## Success Criteria

- Admin selects 2 members → click Merge → dialog opens.
- Preview shows correct counts (verified against backend fixture).
- Merge succeeds; absorbed row disappears.
- Undo within 24h restores absorbed + all FKs.
- Component tests pass; existing list tests still pass.

## Risk

| Risk | Mitigation |
|---|---|
| Admin picks 2 unrelated members by mistake | Preview shows FK counts; if 0 across the board, warn "these members have no transactions in common" |
| Undo fails because new activity | Backend returns 409 with reason; UI shows toast "Cannot undo: new activity since merge" |
| Race: 2 admins merge at same time | Backend row lock; 2nd gets 409 |
| Survivor vs absorbed confusion | Survivor radio uses clearer label "Keep" vs "Absorb into" |

## Security

- Permission check on frontend (admin role) + backend re-check.
- Audit ID exposed only to admins.