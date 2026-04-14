<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-13 -->

# Services

## Purpose
Domain services implementing business logic using DDD (Domain-Driven Design) principles. Each subdirectory represents a bounded context with its own service, optional `protocols.py` (typing.Protocol interfaces), and concrete strategy implementations. Services are instantiated per-request with an `AsyncSession` and use the generic `SQLAlchemyRepository` for data access. All mutating operations log activity via `shared/activity.py`.

## Key Files
| File | Description |
|------|-------------|
| `__init__.py` | Package init (empty) |

## Subdirectories
| Directory | Purpose |
|-----------|---------|
| `auth/` | Registration, login, auto-linking ghost members by phone/email |
| `tenants/` | Tenant CRUD, join/leave by invite code, invite code generation |
| `members/` | Ghost member creation, list, edit, link to user account, balance recalculation |
| `payments/` | Payment orchestration with `PaymentParser` protocol; SePay webhook parser implementation |
| `cash_outs/` | Cash out lifecycle (create/close/cancel) with `SplitStrategy` protocol; equal, custom, percentage split implementations; notes sub-service |
| `notifications/` | Notification orchestration with `NotificationChannel` protocol; in-app database storage implementation |
| `recurring/` | Cron pattern evaluation, auto-creation of cash outs from recurring schedules |
| `reporting/` | Financial summaries, monthly reports, debt simplification algorithm, CSV export |
| `transfers/` | Peer-to-peer transfer creation and balance updates |

## For AI Agents

### Working In This Directory
- Each domain folder is self-contained. Do not import across domains directly; use the shared repository or pass results between services at the router level.
- `protocols.py` files define `typing.Protocol` interfaces with `@runtime_checkable`. Concrete implementations satisfy these protocols structurally (no inheritance required).
- Services receive `AsyncSession` in their constructor and create `SQLAlchemyRepository` instances internally.
- All balance-affecting operations should call `balance.recalculate()` to ensure consistency.

### Testing Requirements
- Test services directly by instantiating with a test `db_session` from `conftest.py`.
- Mock protocol implementations when testing service logic in isolation (e.g., mock `SplitStrategy` to test `CashOutService`).
- Test each strategy implementation independently (see `test_split_strategies.py`, `test_payment_parsers.py`).

### Common Patterns
- **Service constructor**: `class MyService: def __init__(self, db: AsyncSession): self.db = db`
- **Repository usage**: `repo = SQLAlchemyRepository(Model, self.db); result = await repo.get_all(tenant_id=tenant_id)`
- **Activity logging**: `await log_activity(self.db, tenant_id, member_id, "created", "cash_out", entity_id)`
- **Strategy selection**: Services select the appropriate strategy implementation based on a type field (e.g., `split_type == "equal"` -> `EqualSplit()`).

## Dependencies

### Internal
- `../models/` — ORM models for data access
- `../shared/repository.py` — Generic `SQLAlchemyRepository`
- `../shared/activity.py` — `log_activity()` for audit trail
- `../../auth/` — JWT and password utilities (used by auth service)

### External
- sqlalchemy (AsyncSession, select, func)
- uuid

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
