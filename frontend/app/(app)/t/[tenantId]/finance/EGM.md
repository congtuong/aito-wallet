# Finance

## Overview
The tenant finance hub at `/t/{tenantId}/finance`. It is the tabbed home for
everything money-related in a group: the activity tab (expenses, payments,
transfers, audit log), recurring expenses, and the settle tab. The tab and
the open cash-out are both mirrored into the URL so a view can be linked to.

## Interface
- `FinancePage` — default export; wraps `FinanceContent` in a `Suspense`
  boundary with a spinner fallback.
- `FinanceContent` — the hub body; reads `tenantId` from the params promise
  and owns the tab, list, and panel state.
- `onTabChange(value)` — switches the tab and writes `?tab=` into the URL.
- `openCashOut(id)` / `closeCashOut()` — open and close the cash-out detail
  panel, mirrored into `?cashOut=`.
- `refreshAll()` — refreshes the transfers, payments, activities, and
  expenses lists together.
- `tabState` — the `FinanceTabState` bundle handed to `ActivityTab`.
- `initialTab` — the tab read from `?tab=`, defaulting to `"activity"`.
- `cashOutIdParam` — the cash-out id read from `?cashOut=`.

## Invariants
- The tab is driven by the URL. A `?tab=` change in the address bar updates
  the active tab, and switching tabs writes the tab back with
  `router.replace` and `scroll: false` so the scroll position survives.
- Cancelled and rejected payments and transfers are filtered out of the
  lists. The filter runs on the fetched page, not on the server.
- The settlement QR modal is fed the amount and the receiver name resolved
  from the loaded transfer and member lists — a missing member falls back to
  the generic `finance.receiver` label.
- `canApprove` is derived from the current member, so approval rights follow
  the caller's role in the tenant.
- The cash-out detail panel refreshes expenses, transfers, and payments when
  it reports a change.
- A tab query param that differs from the active tab wins over the local
  state, so a shared link always opens the intended tab.

## Side Effects
- Fetches five paginated lists through `usePaginatedData`:
  `memberApi.list`, `cashOutApi.list`, `paymentApi.list`, `transferApi.list`,
  and `activityApi.list`.
- Performs transfer and payment mutations (approve, reject, request review,
  delete) through `useFinanceActions`.
- Opens the bank-transfer QR flow via `SimpleTransferQrModal`.
- Navigates with `router.replace` to mirror the tab and cash-out in the URL.
- Runs a GSAP entrance animation for the header and tab content.

## Verification
- Run: `cd frontend && bun test`
