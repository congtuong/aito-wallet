# courtpay/services/recurring

> Domain rules: `docs/domain/money.md`. This file owns this package's symbols
> and local traps only.

## Overview

Recurring cash-out templates: a saved cash-out shape plus a cron pattern,
executed on a schedule to produce a real `CashOut`. The recurring service
never reaches into the cash-out service to create one — it goes through the
port in `../cash_outs/EGM.md`, so the two domains stay decoupled.

## Interface

### `routes.py` — router prefix `/api/tenants/{tenant_id}/recurring`, tag `recurring`

- `POST /api/tenants/{tenant_id}/recurring` → `RecurringCashOutResponse` (201) — create a recurring cash out. Only admins/owners.
- `GET /api/tenants/{tenant_id}/recurring` → `PaginatedData[RecurringCashOutResponse]`.
- `GET /api/tenants/{tenant_id}/recurring/{recurring_id}` → `RecurringCashOutResponse`.
- `PATCH /api/tenants/{tenant_id}/recurring/{recurring_id}` → `RecurringCashOutResponse`.
- `DELETE /api/tenants/{tenant_id}/recurring/{recurring_id}` — 204.
- `POST /api/tenants/{tenant_id}/recurring/{recurring_id}/toggle` → `RecurringCashOutResponse` — pause/resume.
- `POST /api/tenants/{tenant_id}/recurring/{recurring_id}/execute` → `CashOutFromRecurringResponse` — execute a recurring cash out to create a cash out now.
- `_to_response` — convert the `RecurringCashOut` model to its response schema.

### `service.py`

- `RecurringService`
  - `create(...)`, `get(...)`, `list(...)`, `list_due(...)`, `run_all_due(...)`
  - `toggle(...)`, `update(...)`, `delete(...)`, `execute(...)`
- `_copy_present_fields` — copy the given scalar keys onto a target when present.
- `_normalize_participant_ids` — normalize and validate a line item's participant ids.
- `_read_line_amounts` — read and validate a line item's quantity, unit price and line discount.
- `_apply_order_discount` — validate and subtract the order-level discount from the total.
- `_validate_split_configuration`, `_validate_custom_split`, `_validate_percentage_split` — split-config validation for one recurring line item.
- `_calculate_weekly_next_run` — next run date for a weekly cron pattern.
- `_advance_to_next_month` — move `next_run` into the following month, clamping to its last day.
- `_calculate_monthly_next_run` — next run date for a monthly cron pattern.

## Invariants

- **Only admins/owners create or mutate a recurring template.** A regular
  member cannot attach a recurring charge to the group.
- **A custom split must cover exactly the selected participants.** A
  percentage split must also cover exactly the selected participants and
  total 100%.
- **The order-level discount is subtracted from the total**, and a discount
  larger than the total is rejected.
- **The next run is derived from the cron pattern.** A monthly run that
  lands on a short month is clamped to that month's last day rather than
  spilling into the next one.
- **An update is partial.** Only the fields present in the payload are
  copied onto the row.
- **The recurring template is not a cash-out.** Executing it produces a
  separate `CashOut` row through the cash-out port; the template stays
  intact for the next cycle.

## Side Effects

- Database reads and writes on `recurring_cash_outs`.
- On `execute` / `run_all_due`, creates a real `CashOut` (with its line
  items and splits) through the cash-out service — which in turn creates
  settlement transfers and updates member balances.
- Advances the template's `next_run` and `is_active` state.
- `run_all_due` is driven by the recurring runner in `../../tasks/EGM.md`.

## Verification

- Run: `cd backend && uv run pytest`
