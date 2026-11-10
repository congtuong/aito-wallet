# Calendar

## Overview
The tenant calendar at `/t/{tenantId}/calendar` — the unified events surface.
It shows a Google-Calendar-style month grid, a day side panel, and modal
create/view/convert flows. This page replaced the old separate events hub.

It also hosts the iCal subscription dialog so a member can mirror the tenant
schedule into their own calendar client.

## Interface
- `CalendarPage` — default export; owns the month anchor, the day selection,
  the status filter, and the modal state machine.
- `ALL_STATUSES` — the four event statuses: `open`, `voting_closed`,
  `converted`, `cancelled`.
- `StatusKey` — type alias for `EventListResponse["status"]`.
- `startOfDay(d)` / `isoDayKey(d)` — local helpers that normalise a `Date` to
  the start of its day and to a `YYYY-M-D` key for same-day matching.
- `refresh()` — bumps `refreshTick`, which re-triggers `useEventsByMonth`.
- `handleDaySelect(date)` — opens the day panel for the clicked day.
- `handleCreateClick(start, end?)` — opens the create modal with the given
  prefill range.
- `handleCreateFromHeader()` — opens the create modal defaulting to
  tomorrow at 19:00.
- `openEventInModal(ev)` — loads the full event and opens the view modal.
- `closeModal()` / `backFromModal()` — dismiss the modal; `backFromModal`
  restores the day panel the user came from.
- `handleRequestConvert(eventId)` — opens the convert-to-cash-out dialog.
- `toggleStatus(key)` — toggles one status in the filter set.
- `monthAnchor` / `selectedDate` / `statusFilter` / `refreshTick` — the
  calendar's primary state.

## Invariants
- `tenantId` comes from the params promise and is required by every event
  and member request.
- All four statuses selected means "no filter"; `statusesForHook` is `null`
  in that case so the hook does not filter server-side.
- Changing the month anchor clears the day selection, but changing the day
  selection alone never clears it — otherwise clicking a next-month spillover
  cell in the grid would immediately dismiss the panel.
- `dayEvents` only includes events whose `start_time` falls on the selected
  day, sorted by start time ascending. Events without a `start_time` are
  excluded.
- The member lookup passed to the event modal is built from the paginated
  member list with a page size of 200.
- The create modal closes the day panel on open so the modal gets the screen
  edge; `backFromModal` restores it.
- The header "new event" default is tomorrow at 19:00 — the common evening
  slot — rather than "now".
- The member list is read-only here; the calendar issues no member mutations.

## Side Effects
- Fetches the tenant's events for the visible month via `useEventsByMonth`,
  refetching when the month anchor, the status filter, or `refreshTick`
  changes.
- Fetches the tenant member list via `memberApi.list` through
  `usePaginatedData`.
- Fetches a single event detail via `eventApi.get` when an event is opened.
- Mutations are delegated to the child components (`EventModal`,
  `ConvertEventDialog`, `SubscribeIcalDialog`).
- Shows an error toast when the event detail cannot be loaded.

## Verification
- Run: `cd frontend && bun test`
