# Finance Helpers

## Overview
Centralised status presentation for the finance feature. It maps the raw enum
strings coming from the backend onto localized labels and Tailwind tone classes
so every finance tab renders a status the same way.

## Interface
- `StatusKind` — the status families the helper understands: `"cashout"`,
  `"payment"`, `"transfer"`, `"activity"`, `"batch"`.
- `StatusPresentation` — `{ label: string; tone: string }`, where `tone` is the
  Tailwind utility string for the badge background, text, and border.
- `activityEntityLabel(raw, t?)` — turns a raw entity type (`cash_out`,
  `payment`, `transfer`, `settlement`, `member`, `tenant`) into a friendlier
  noun; falls back to the snake_case value with underscores replaced by spaces.
- `statusLabel(raw, kind, t?)` — the label for a raw status value of the given
  kind.
- `statusTone(raw, kind)` — the Tailwind tone class for a raw status value of
  the given kind.
- `statusPresentation(raw, kind, t?)` — the combined `{ label, tone }` result.

(kind is `StatusKind`; raw is the raw status string; `t` is the caller's
translator and is optional — without it the English table is used.)

## Invariants
- The helper is pure: it never calls the translator itself, it receives one.
  `statusLabel(raw, kind, t)` resolves the label through `t` (falling back to
  the English table), so a status label stays translatable at the call site.
- Unknown status values fall back to the neutral slate tone rather than
  throwing — a new backend status must degrade gracefully, not crash the tab.
- The tone palette is the amber / primary / emerald / destructive / slate set
  already used by `FinanceTabViews`; a new tone must be added to that palette
  instead of introducing a one-off colour.
- Two tables are involved and must not be conflated: `activityEntityLabel` maps
  the raw *entity type* (`cash_out`, `payment`, `transfer`, `settlement`,
  `member`, `tenant`), while `statusLabel(raw, "activity")` maps the raw
  *action* enum (`CREATE_CASH_OUT`, `CLOSE_CASH_OUT`, …) from the separate
  activity-label table.

## Side Effects
- None. Pure functions over plain strings; no state, no network, no storage.

## Verification
- Run: `cd frontend && bun test`
