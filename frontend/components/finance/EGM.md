# Finance

## Overview
The finance hub. It gathers the group ledger in one place: the activity feed,
the expense / payment / transfer / history views, the recurring-expense tab,
and the settle tab that opens and confirms settlement batches.

## Interface
- `FinanceTabViews` — the four ledger views; exports `ExpensesView`,
  `PaymentsView`, `TransfersView`, `HistoryView`, and the helper
  `getTransferStatusColor` — a thin wrapper over the shared helper's transfer
  tone, so the public export stays while the mapping has a single owner.
- `FinanceTabs` — the tab bar; renders the `FinanceTab` descriptors it is
  given.
- `FinanceSummary` — the headline totals of the hub.
- `SettleTab` — the settle tab (metric strip, debt panel, batch list, and the
  settlement dialogs).
- `SettlementQuickAccess` — the shortcut entry into the settle flow.
- `RecurringTab` — the recurring-expense tab.
- `ActivityTab` — the activity tab.
- `FinanceTab`, `RecurringTabProps`, `SettleTabProps` — the type contracts.
- Subdirectories:
  - [Helpers](./helpers/EGM.md) — the shared status presentation helper.
  - [Hooks](./hooks/EGM.md) — the pagination hook.
  - [Parts](./parts/EGM.md) — the finance cards, lists, and dialogs.
  - [Types](./types/EGM.md) — the recurring-expense shapes.
  - [UI](./ui/EGM.md) — the feature's local dialog and pagination primitives.

## Invariants
- The tab bar renders whatever `FinanceTab` descriptors the page passes it;
  `FinanceTab.value` is an open string, so the ids live with the finance page,
  which owns both the descriptor list and the matching tab content.
- Status labels and badge tones for the status families the shared helper
  covers (cash-out, payment, transfer, activity, batch) come from
  `finance/helpers/finance-status.ts`. A surface that renders a status outside
  those families — the recurring template's `active`/`paused` flag — maps it
  locally.
- Amounts are integer VND rendered through the shared formatter.
- Paged lists use the shared `usePaginatedData` hook and the
  `PaginationControls` primitive; a list must not implement its own paging.
- The settle flow is the only place that creates a settlement, and confirming a
  settlement sends the **paid** amount explicitly — the client never
  recomputes it.
- A client-side filter over a server page must never hide the pager: when the
  visible rows are empty but `totalPages > 1`, the pager stays rendered so
  older activity remains reachable. The empty copy must say the page is
  filtered, not that the ledger is empty.
- The four ledger views share one filter/merge contract so a row means the
  same thing in every view.
- The tab bar reflects the current route, so a deep link restores the tab.

## Side Effects
- Issues the finance API calls: the paged activity / recurring / batch lists,
  the settlement create / confirm / bulk-create calls, and the recurring
  expense create / update / delete calls.
- Surfaces failures through the `sonner` toast.
- The settle tab animates with GSAP and honours the reduced-motion preference.

## Verification
- Run: `cd frontend && bun test`
