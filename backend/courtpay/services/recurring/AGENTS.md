<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# Recurring Service

## Purpose
Manages recurring cash out schedules that automatically create new cash outs based on cron patterns. Each `RecurringCashOut` stores a cron expression, participant IDs (JSONB array), and a `next_run` timestamp. The service evaluates which recurring cash outs are due and creates corresponding `CashOut` records via the `CashOutService`. Supports toggling active/inactive status.

## Key Files
| File | Description |
|------|-------------|
| `service.py` | `RecurringService` — CRUD for recurring cash outs, toggle active/inactive, evaluate cron patterns to find due items, auto-create cash outs from due schedules. Updates `next_run` after each execution |
| `routes.py` | The FastAPI router for this service — the HTTP surface of `RecurringService`. `courtpay/routers/recurring.py` re-exports it as a shim |
| `__init__.py` | Package init |

## For AI Agents

### Working In This Directory
- Cron evaluation is done inline in the service (not via an external scheduler like Celery). The `next_run` field determines when a recurring cash out should fire next.
- When a recurring cash out fires, it creates a `CashOut` with the stored title, category, total_amount, split_type, and participant_ids.
- `participant_ids` is stored as JSONB array of string UUIDs. These are resolved to `TenantMember` records at execution time.
- The service handles the case where participants may have left the tenant since the recurring was created.

### Testing Requirements
- Test CRUD operations for recurring cash outs.
- Test toggle active/inactive.
- Test cron evaluation and next_run calculation.
- Test auto-creation of cash outs from due recurring schedules.
- See `tests/test_recurring.py` for coverage.

### Common Patterns
- **Cron evaluation**: Compare `next_run` to current time to determine if a recurring cash out is due.
- **Next run update**: After creating a cash out, calculate and update `next_run` based on the cron pattern.
- **Participant resolution**: Convert JSONB string UUIDs to `TenantMember` objects, skipping any that no longer exist.

## Dependencies

### Internal
- `../../models/recurring_cash_out.py` — `RecurringCashOut` model
- `../cash_outs/service.py` — `CashOutService` (for creating cash outs from recurring schedules)
- `../../shared/repository.py` — `SQLAlchemyRepository`
- `../../shared/activity.py` — `log_activity()`

### External
- sqlalchemy (AsyncSession)
- uuid
- datetime

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
