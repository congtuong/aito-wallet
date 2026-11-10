# Dashboard Types

## Overview
Report type module for the dashboard feature. It declares the aggregate shapes
the dashboard cards and charts consume.

## Interface
- `CategorySummary` — a per-category roll-up (label plus the amount and/or
  count for that category).
- `ReportSummary` — the overall dashboard summary, aggregating category
  summaries and headline totals.
- `DebtEntry` — a single debt edge (`from_member_id`, `from_name`,
  `to_member_id`, `to_name`, `amount`) rendered by `DebtGraph` and the debt
  charts.
- `index.ts` — re-exports the module's types.

## Invariants
- `DebtEntry.amount` is an integer VND value; consumers format it through
  `formatVnd` or `Intl.NumberFormat` and never inline a currency format.
- A debt edge is directed: `from_member_id` owes `to_member_id`. Consumers must
  not swap the direction when rendering.
- `ReportSummary` is the single aggregate shape shared by the dashboard cards;
  a card must not derive its own parallel totals.
- The module is type-only — no runtime values.

## Side Effects
- None. Pure type declarations.

## Verification
- Run: `cd frontend && bun test`
