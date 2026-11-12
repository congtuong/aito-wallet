# Hooks (Cross-Feature React Hooks)

## Overview

The shared React hooks used by more than one feature: a stale-while-revalidate fetch primitive, the active-tenant resolver, the dashboard data aggregator, the finance action handlers, the notification list state, the caller's own membership, the month-scoped event query, and the GSAP animation hooks.

Hooks that only one feature uses belong to that feature (for example `components/events/hooks/`, `components/finance/hooks/`). Everything here follows the `use-*.ts` naming convention and returns data rather than rendering.

## Interface

- `useCachedFetch<T>(url: string | null, opts?: { initial?, skip?, onSuccess? }): { data, isLoading, error, refresh }` — SWR-style fetch against a raw URL (`use-cached-fetch.ts`).
- `clearCachedFetch(url: string)` — drops one entry from the shared cache (`use-cached-fetch.ts`).
- `useCurrentTenant(): { urlTenantId?, storedTenantId?, tenantId? }` — resolves the active tenant from URL plus storage (`use-current-tenant.ts`).
- `useCurrentTenantMember(tenantId?): MemberResponse | null` — the caller's own membership row, resolved through `members/me` (never from a member-list page) then fetched for its balance fields (`use-current-tenant-member.ts`). Use it for permission gates and "my position" figures.
- `useTenantDashboardData(tenantId: string | undefined): TenantDashboardData` — aggregates tenant, members, cash-outs, transfers, report and debt summaries, and upcoming recurring cash-outs (`use-tenant-dashboard-data.ts`).
- `useFinanceActions({ tenantId, transfers, payments, refresh, t }): FinanceActions` — the per-transfer approve / reject / request-review / delete handlers (`use-finance-actions.ts`).
- `FinanceActions` — `{ isProcessing, approve, reject, requestReview, remove }` (`use-finance-actions.ts`).
- `getActionBadgeVariant(action: string)` — maps an action name to a badge variant (`use-finance-actions.ts`).
- `canApproveTransfer(transfer, currentMember): boolean` — the approve permission rule (`use-finance-actions.ts`).
- `useNotifications(t, pageSize?): UseNotificationsResult` — the global notifications list state (`use-notifications.ts`).
- `NotificationFilter` — `'all' | 'unread'` (`use-notifications.ts`).
- `UseNotificationsResult` — `{ items, loading, page, pageSize, totalPages, filter, setFilter, setPage, setPageSize, markRead, markAllRead, refresh, markReadLocalId }` (`use-notifications.ts`).
- `useEventsByMonth(tenantId, monthAnchor, statuses?, refreshKey?): { events, isLoading, error }` — the month-scoped event query (`use-events-by-month.ts`).
- `ACTIVE_STATUSES` — the default active event statuses: `open`, `voting_closed`, `converted` (`use-events-by-month.ts`).
- `useInitialAnimation(ref, animation?, deps?)` — runs a GSAP entrance tween once on mount, or when `deps` change (`use-initial-animation.ts`).
- `useListAnimation(ref, items)` — animates a list's children whenever the `items` array reference changes (`use-list-animation.ts`).

## Invariants

- `useCachedFetch` returns cached data instantly (stale is acceptable) and revalidates in the background; a failed revalidation keeps the cached data and only clears it when there was none.
- The `useCachedFetch` cache is module-level and survives unmount/remount within the same browser session, keyed by URL, with a 60-second TTL. It is shared across all hook instances — `clearCachedFetch(url)` is the only way to invalidate a single entry.
- `useCachedFetch` with `skip: true` or a `null` URL performs no request and leaves `isLoading` false.
- The `onSuccess` callback is held in a ref and invoked after the data lands, so a changing callback identity does not retrigger the fetch.
- `useCurrentTenant` gives the URL tenant precedence over the stored one, and writes the URL tenant into storage on every URL change, so storage stays in sync with the route.
- `useCurrentTenant` reflects a URL change immediately during render rather than waiting for the effect, so a page never renders one render with a stale tenant.
- `useTenantDashboardData` issues its reads through `Promise.allSettled`, so one failing endpoint does not blank the whole dashboard; each slice is applied independently.
- The debt-summary and recurring-cash-out reads are individually `.catch()`-guarded and degrade to `null` / empty rather than rejecting the batch.
- `upcomingRecurring` keeps only entries with `is_active` and a `next_run`, sorts them by `next_run` ascending, and caps the list at 3.
- `useTenantDashboardData` with an `undefined` `tenantId` performs no requests.
- `useFinanceActions` runs one action at a time — `isProcessing` holds the id of the in-flight action and is cleared in a `finally` block, so a rejected action never leaves the flag stuck.
- `remove` asks for browser confirmation (`confirm`) before deleting, and shows a different confirmation message when the transfer is linked to a cash-out.
- `canApproveTransfer` requires a current member, a transfer in the `progressing` status, and either the recipient, an `owner`, or an `admin`.
- `getActionBadgeVariant` returns one of `default`, `secondary`, `destructive`, `outline`; the action comparison is case-insensitive.
- `useNotifications` resets to page 1 whenever the filter changes.
- `useNotifications` guards against out-of-order responses with an incrementing request id — a stale response is discarded.
- `useNotifications.setPageSize` is a stub: the page size is fixed by the hook, so the setter must not be relied on to change it.
- `useNotifications` always reads the **global** notification list (`/api/notifications/me`).
- `useEventsByMonth` filters client-side over a 42-day window aligned to the Monday-start calendar grid, so events on spillover days (the 1st of the next month shown at the grid edge) are not hidden.
- `useEventsByMonth` with `statuses: null` or an empty array means "no status filter".
- The `statuses` array is reduced to a sorted signature so an equal-but-reordered array does not retrigger the fetch.
- `useInitialAnimation` reverts its GSAP context on cleanup, so a re-run never leaves a stale inline style on the element.
- `useListAnimation` skips the initial mount — it exists to animate pagination changes and must not compete with the page-enter animation.
- The animation hooks use the motion tokens (`E.quart`, `E.expo`) rather than hard-coded easing strings.

## Side Effects

- **Network**: `useCachedFetch` calls `fetch` against the given URL. `useTenantDashboardData`, `useFinanceActions`, and `useNotifications` call the `@/lib/api` domain clients. `useEventsByMonth` calls `eventApi.list`.
- **Storage**: `useCurrentTenant` reads and writes `courtpay_last_tenant_id` through `@/lib/context/storage`.
- **Animation**: `useInitialAnimation` and `useListAnimation` create GSAP tweens that write inline styles onto the bound elements, and revert them on cleanup.
- **UI**: `useFinanceActions` and `useNotifications` raise `sonner` toasts for success and failure.
- **Browser dialogs**: `useFinanceActions.remove` calls `confirm()`.
- **Console**: `useNotifications` logs a failed notification load and `useFinanceActions.remove` logs a failed delete.
- **Module state**: the `useCachedFetch` cache is a module-level `Map` shared by every hook instance.

## Verification

- Run: `cd frontend && bun test`
