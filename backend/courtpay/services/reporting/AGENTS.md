<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# Reporting Service

## Purpose
Provides financial reporting for tenants: summary totals, monthly breakdowns, debt simplification, and CSV data export. The debt simplification algorithm minimizes the number of transactions needed to settle all debts within a group. The CSV export module generates a comprehensive download of all tenant financial activity.

## Key Files
| File | Description |
|------|-------------|
| `service.py` | `ReportingService` — `get_summary(tenant_id)` (totals: payments, cash outs, transfers), `get_monthly(tenant_id, year, month)` (breakdown by month), `get_debts(tenant_id)` (who owes whom), orchestrates debt simplification and CSV export |
| `debt.py` | `simplify_debts(debts: list[Debt]) -> list[dict]` — pure algorithm that calculates net balance per member, separates debtors and creditors, and matches them to minimize total transactions. Uses a greedy two-pointer approach |
| `export.py` | `export_to_csv(db, tenant_id, format="csv")` — queries payments, cash outs, and transfers; joins with TenantMember for names; writes to CSV with columns: Type, Date, From/Member, To/Created By, Amount, Description. Returns CSV string |
| `routes.py` | The FastAPI router for this service — the HTTP surface of `ReportingService`. `courtpay/routers/reporting.py` re-exports it as a shim |
| `__init__.py` | Package init |

## For AI Agents

### Working In This Directory
- `debt.py` is a pure algorithm module — no database dependencies. It takes a list of debt dicts and returns a simplified list.
- The `Debt` protocol in `debt.py` expects `from_member_id`, `to_member_id`, `amount` fields (accessed as dict keys, not attributes).
- `export.py` uses `StringIO` + `csv.writer` to build the CSV in memory. It joins across Payment, CashOut, Transfer, and TenantMember tables.
- The service aggregates data from multiple models to produce reports.

### Testing Requirements
- Test `simplify_debts` with various scenarios: no debts, circular debts, single debtor/creditor, multiple matches.
- Test CSV export with populated data and verify column structure.
- Test summary and monthly report aggregation.
- See `tests/test_reports.py`, `tests/test_reports_router.py`, `tests/test_debt.py`.

### Common Patterns
- **Debt simplification**: `simplified = simplify_debts(raw_debts)` — pass list of `{from_member_id, to_member_id, amount}` dicts.
- **CSV export**: `csv_string = await export_to_csv(db, tenant_id)` — returns full CSV as string.
- **Report aggregation**: Query with `func.sum()` and `group_by()` for totals, then assemble into response schema.

## Dependencies

### Internal
- `../../models/payment.py` — `Payment` model
- `../../models/cash_out.py` — `CashOut`, `CashOutParticipant` models
- `../../models/transfer.py` — `Transfer` model
- `../../models/tenant_member.py` — `TenantMember` model
- `../../shared/repository.py` — `SQLAlchemyRepository`

### External
- sqlalchemy (AsyncSession, select, func)
- csv, io.StringIO (for export)
- uuid

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
