# Members Parts

## Overview
The sub-component layer of the members feature. It holds the archive panel's
pieces (header, search input, table, restore dialog, loading/empty states) and
the debt panel's pieces (summary header and tiles, debt pair rows and
sections, transfer lines, settle modal), plus the member-detail body pieces.

## Interface
Archive:
- `ArchivePanelHeader` — the archive panel's header.
- `ArchiveSearchInput` — the archive search field.
- `ArchiveMemberTable` — the archived-members table.
- `ArchiveRestoreDialog` — the restore confirmation dialog.
- `ArchiveLoadingState` / `ArchiveEmptyState` — the archive's loading and empty
  states.

Debt:
- `DebtSummaryHeader` — the debt panel's header.
- `DebtSummaryTiles` / `SummaryTileProps` — the debt summary tiles.
- `DebtPairSection` / `DebtPairSummary` — one debtor's section.
- `DebtPairRow` / `DebtStatusBadge` — one debt row and its status badge.
- `DebtTransferLine` — one transfer inside a debt pair.
- `DebtPanelContent` — the composed debt panel.
- `DebtSettleModal` — the settle-up dialog for a debt pair.

Member detail:
- `MemberDetailHeader` — the detail header (the feature root also ships a
  `MemberDetailHeader.tsx`; the two are separate surfaces).
- `MemberDetailActionBar` — the detail action row.
- `MemberDetailBody` — the detail body.
- `MemberDetailLoadingState` — the detail loading placeholder.

## Invariants
- The archive states are explicit: a loading archive renders
  `ArchiveLoadingState`, an empty archive renders `ArchiveEmptyState` — neither
  may be expressed as an empty table.
- The restore flow always goes through `ArchiveRestoreDialog`, which is a thin
  adapter: the table's restore trigger only selects the member, and the
  confirmation UI plus the `memberApi.restore` call are owned by the
  feature-root `RestoreMemberDialog`.
- A debt pair is directed: the row shows who owes whom, and the settle modal
  settles exactly that direction.
- The debt summary tiles and the debt pair rows are two renderings of the same
  debt data and must not diverge.
- The member-detail pieces are presentational and fully controlled.
- Every part is a client component where it needs browser behaviour (the
  dialogs, the search input); the purely presentational ones stay stateless.

## Side Effects
- The parts issue no API calls of their own: `ArchiveRestoreDialog` renders the
  feature-root `RestoreMemberDialog`, which owns the `memberApi.restore` call and
  the `sonner` toast, and `DebtSettleModal` renders the transactions-layer
  `SettlementQrModal`, which owns the settlement calls.
- The archive table's search filters the list in memory.

## Verification
- Run: `cd frontend && bun test`
