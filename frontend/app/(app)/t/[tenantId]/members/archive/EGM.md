# Members Archive

## Overview
The deep-linkable archive view at `/t/{tenantId}/members/archive`. It renders
the shared `ArchiveSidePanel` in the permanently-open state so a member who
arrives from a bookmark or a shared link lands in the same UX as the
slide-over entrypoint, rather than on a bare page with a button.

## Interface
- `ArchivePage` — default export; reads `tenantId` from the params promise
  and mounts the archive side panel.
- `ArchiveSidePanel` — child component (`@/components/members/ArchiveSidePanel`);
  owns the archived-member list, the restore action, and the permanent-delete
  action.

## Invariants
- The side panel is mounted with `open` and a no-op `onOpenChange`, so the
  page cannot be dismissed into an empty route.
- Restore and delete are owned by the side panel, not by this page. A
  successful restore does not trigger a list refresh here — the panel removes
  the row optimistically and the member navigates back to the list to see
  the update.
- The back link points at `/t/{tenantId}/members`.

## Side Effects
- The `ArchiveSidePanel` child fetches the archived members and performs the
  restore and permanent-delete mutations.

## Verification
- Run: `cd frontend && bun test`
