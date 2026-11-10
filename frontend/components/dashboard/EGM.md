# Dashboard

## Overview
The dashboard surface. It summarises the signed-in member's position, the
group's month-to-date activity, the queue of things waiting for them, and the
debt charts.

## Interface
- `MyPositionCard` — the signed-in member's net position.
- `ThisMonthStats` — the month-to-date totals.
- `ActionQueue` — the list of pending actions for the member.
- `QuickActionsCard` — the entry point to the quick-action overlay.
- `DashboardCharts` — the chart region (per-member debt and daily activity).
- `ActionQueueProps`, `DashboardChartsProps`, `MyPositionCardProps`,
  `ThisMonthStatsProps` — the props contracts.
- Subdirectories:
  - [Parts](./parts/EGM.md) — the chart components and the chart data helpers.
  - [Types](./types/EGM.md) — the report and debt shapes.

## Invariants
- Every card receives its data through props — the dashboard cards do not
  fetch; the page that mounts them owns the loading.
- Amounts are rendered as integer VND through the shared formatter; no card
  inlines a currency format.
- The dashboard charts are driven by the helpers in `parts/dashboard-chart-data.ts`
  so the pie and the column chart stay consistent with the rest of the app.
- The action queue is ordered and deduplicated by the page, not by the card.
- The quick-actions card opens the shared quick-action overlay through the
  quick-action context; it must not implement its own overlay.
- Animations honour the reduced-motion preference.

## Side Effects
- `QuickActionsCard` opens the quick-action overlay, which performs the API
  work of the selected action.
- `ActionQueue` animates its entrance with GSAP through `whenMotionAllowed` and
  reverts the timeline on unmount; the other dashboard cards rely on CSS
  animation classes only.
- No direct data fetching inside the cards.

## Verification
- Run: `cd frontend && bun test`
