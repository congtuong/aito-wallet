# PaginationControls

## Overview
Page-navigation control for the paginated finance lists (activity, recurring
expenses, settlement batches). It renders numbered page buttons with ellipsis
truncation, prev/next chevrons, and an optional page-size selector.

## Interface
- `PaginationControlsProps` — `currentPage`, `totalPages`, `onPageChange`,
  optional `pageSize`, optional `onPageSizeChange`, optional `className`.
- `PaginationControls` — the control component.

## Invariants
- The component renders nothing when `totalPages <= 0`; an empty result set is
  therefore expressed by absence, not by a disabled control.
- At most five numbered page buttons are shown; wider ranges collapse into
  `...` ellipses that are not interactive.
- `currentPage` and `totalPages` are 1-based.
- The page-size selector is only rendered when both `pageSize` and
  `onPageSizeChange` are supplied.
- The control is fully controlled — it never changes the page or page size on
  its own, it only reports the requested value through the callbacks.

## Side Effects
- None. No state is held internally beyond derived render output; no effects, no
  network calls, no storage writes.

## Verification
- Run: `cd frontend && bun test`
