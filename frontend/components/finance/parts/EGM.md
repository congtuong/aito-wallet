# Finance Parts

## Overview
The sub-component layer of the finance feature. It contains the finance hub
cards (net position, pending outgoing, active settlements), the settle-tab
parts (metric strip, debt panel, batch list, settlement dialog), the recurring
expense parts (header, summary, list, pagination, create/edit/delete dialogs),
and the activity parts (count tiles, filter bar, all/selected views).

## Interface
- `Translate` — the translator function type used by the finance parts.
- `FinanceNetPositionCard` — the net position summary card.
- `FinancePendingOutgoingCard` — the pending outgoing payments card.
- `FinanceActiveSettlementsCard` — the active settlements card.
- `SettleTabHeader` — the settle tab's header.
- `SettleMetricStrip` / `MetricChipProps` — the settle tab's metric chips.
- `SettleDebtPanel` / `SettleDebtPanelItem` — the per-member debt panel.
- `SettleBatchList` / `SettleBatchFilter` — the settlement batch list and its
  filter.
- `SettleSettlementDialog` / `SettleBatchQrModalProps` /
  `SettleTargetQrModalProps` — the settlement confirmation dialogs and their QR
  modals.
- `RecurringTabHeader`, `RecurringTabSummary`, `RecurringTabList`,
  `RecurringTabItemCard`, `RecurringTabPagination` — the recurring expense
  surface.
- `RecurringCreateDialog`, `RecurringEditDialog`, `RecurringDeleteDialog` — the
  recurring expense dialogs.
- `ActivityCountTiles` / `ActivityCounts` — the activity count tiles.
- `ActivityFilterBar` / `ActivityFilter` / `ActivityFilterOption` — the
  activity filter row.
- `ActivityAllView` / `ActivitySelectedView` — the two activity list views.

## Invariants
- Status labels and badge tones for the families the shared finance status
  helper covers (cash-out, payment, transfer, activity, batch) come from that
  helper, not from a per-card mapping. The recurring template's
  `active`/`paused` flag is outside those families and is mapped by
  `RecurringTabItemCard`.
- Amounts are rendered as integer VND through the shared formatter; no card
  inlines a currency format.
- `ActivityAllView` is the summary tab: count tiles plus the filter bar.
  `ActivitySelectedView` is the ledger tab: the four ledger views
  (`ExpensesView`, `PaymentsView`, `TransfersView`, `HistoryView`) rendered for
  the currently selected filter.
- The settle debt panel and the batch list are two views of the same
  settlement state; they must not derive divergent totals.
- The recurring list is paginated through the shared `usePaginatedData` hook and
  the `PaginationControls` primitive; a part must not fetch the list itself.
- The dialogs are controlled and report through callbacks — they never close
  themselves except by invoking the parent's change handler.
- The parts are presentational; they do not fetch data themselves.

## Side Effects
- None directly. The parts receive already-loaded data and callbacks; the API
  calls live in the parent tabs (`../EGM.md`).

## Verification
- Run: `cd frontend && bun test`
