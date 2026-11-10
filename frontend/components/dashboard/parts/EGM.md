# Dashboard Parts

## Overview
Chart building blocks for the dashboard feature: a per-member debt pie chart and
a 30-day owed/settled column chart, plus the pure data-shaping helpers that
feed them.

## Interface
- `DashboardDebtByMemberChart` — the per-member debt distribution chart.
- `DashboardDebtDailyChart` — the daily owed/settled/net column chart.
- `PIE_COLOR_TOKENS` — the CSS custom-property names the pie chart draws from
  (`--chart-1`, `--chart-3`, `--chart-2`, `--chart-5`, `--chart-4`,
  `--signal-info`, `--signal-success`, `--signal-warning`).
- `DAYS_WINDOW` — the number of days the daily chart covers (`30`).
- `PieDatum` — `{ name, value }` slice datum.
- `DailyDatum` — `{ key, label, date, owed, settled, net }` column datum.
- `buildPieData(members)` — turns member records into pie slices.
- `buildColumnData(cashOuts, transfers, locale)` — buckets expenses and
  transfers into the daily window.

## Invariants
- The pie chart is driven by `PIE_COLOR_TOKENS`, not by hard-coded hex values.
  Recharts writes these straight into an SVG `fill` attribute, and an SVG
  presentation attribute cannot resolve `var(--token)`, so the tokens are read
  out of the cascade and flattened at render time — naming the tokens here is
  what keeps the charts on the theme.
- `buildPieData` only includes members whose `remaining_debt` is greater than
  zero, and sorts the slices by value descending.
- `buildColumnData` always produces exactly `DAYS_WINDOW` buckets ending with
  today (local midnight), oldest first, each keyed by the `YYYY-MM-DD` slice of
  its ISO date.
- Cancelled expenses are excluded from the "owed" column.
- The locale argument (`"vi"` or anything else) selects the `vi-VN` or `en-US`
  date format for the axis labels.
- The helpers are pure: they never mutate the cash-out / transfer / member
  objects they receive.

## Side Effects
- None. The helpers are pure; the chart components render SVG through Recharts
  and hold no network or storage behaviour.

## Verification
- Run: `cd frontend && bun test`
