# courtpay/services/reporting

## Overview

Read-only reporting over a tenant's financial history: a summary, a monthly
breakdown, a debt report, a CSV export, and the admin activity feed. The
debt simplification algorithm lives here as a pure function — it removes
intermediate parties and cancels opposite transactions so the result is the
minimum set of transfers.

## Interface

### `routes.py` — router prefix `/api/tenants/{tenant_id}/reports`, tag `reports`

- `GET /api/tenants/{tenant_id}/reports/summary` → `ReportSummary` — aggregate statistics including total payments (verified only), total cash outs (closed only), total transfers and per-category totals.
- `GET /api/tenants/{tenant_id}/reports/monthly` → `list[MonthlyBreakdown]` — monthly totals, sorted by month.
- `GET /api/tenants/{tenant_id}/reports/debts` → `PaginatedData[DebtEntry]` — who owes whom, simplified.
- `GET /api/tenants/{tenant_id}/reports/export` → `ExportResponse` — export the tenant's data (currently `csv` only).

### `activity.py` — router prefix `/api/activity`, tag `activity`

- `GET /api/activity/{tenant_id}` → `PaginatedResponse[ActivityResponse]` — the tenant's activity log. Optional filters: `event` (exact match on `action`), `actor` (member id), `from` / `to` (dates).
- `ActivityResponse` — the activity-row schema.
- `_apply_activity_filters` — narrow the activity-log query with the optional admin filters.
- `_count_activity` — count the rows matched by the filtered query.
- `_fetch_activity_items` — fetch one page of activity rows for the filtered query.

### `service.py`

- `ReportingService`
  - `summary(...)`
  - `monthly_breakdown(...)`
  - `debts(...)`
- `to_date` — normalize a month-bucket value to a `date`.
- `_build_raw_debts` — raw debt entries built from actual remaining amounts.
- `_build_debt_entries` — convert simplified debts into `DebtEntry` rows with member names.

### `debt.py`

- `Debt` — `Protocol` for a debt entry.
- `simplify_debts(debts) -> list[Debt]` — calculate net balances, collect debtors and creditors, and match them to minimise the number of transfers.
- `_calculate_net_balances`, `_collect_debtors`, `_collect_creditors`, `_match_debtors_to_creditors`, `_settle_pair` — the algorithm's steps.

### `export.py`

- `export_to_csv(db, tenant_id, format="csv", ...)` — export the tenant's data as CSV.
- `_format_created_date` — render a timestamp for the CSV `Date` column.
- `_write_topup_rows` — Transfers with `from_member_id IS NULL`.
- `_write_cash_out_rows` — cash-out rows.
- `_write_transfer_rows` — member-to-member transfers (`from_member_id IS NOT NULL`).

## Invariants

- **The summary counts only settled money.** Total payments count verified
  payments only; total cash outs count closed ones only.
- **The debt report uses the *remaining* amounts**, not the original
  amounts — a partially paid debt contributes only what is still owed.
- **Simplification minimises the number of transfers.** Netting is
  computed from balances, so the result never contains a redundant
  intermediate hop.
- **The export separates topups from member-to-member transfers** — a
  topup is a Transfer with `from_member_id IS NULL`, and it is written to
  its own row group.
- **The activity feed is admin-only** and every filter narrows the query
  server-side; the count query uses the same filters as the page query, so
  `total` matches the returned rows.

## Side Effects

- Read-only database queries over `transfers`, `cash_outs`,
  `tenant_members` and `activity_logs`. There is no `payments` table —
  it was merged into `transfers` in migration `005`.
- The CSV export builds the file in memory and returns it as a response
  payload — no file is written to disk.
- No outbound network calls.

## Verification

- Run: `cd backend && uv run pytest`
