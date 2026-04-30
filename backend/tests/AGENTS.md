<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# Tests

## Purpose
Test suite for the Badminton Fee Management backend. Uses pytest-asyncio with an in-memory SQLite database (via aiosqlite) that replaces PostgreSQL-specific types (UUID, JSONB) for compatibility. Contains 26 test files covering all domains: authentication, member management, cash outs, payments, transfers, reporting, notifications, recurring events, webhooks, multi-tenant isolation, and integration scenarios.

## Key Files
| File | Description |
|------|-------------|
| `conftest.py` | Core fixtures: monkey-patches `app.config.settings` for test env, provides `setup_db` (creates/drops tables per test), `db_session`, `async_client` (httpx AsyncClient with dependency overrides), `make_uuid()` helper |
| `test_auth.py` | User registration, login, token validation |
| `test_balance.py` | Member balance calculation |
| `test_balance_consistency.py` | Balance consistency across operations |
| `test_cash_outs.py` | Cash out CRUD, close, cancel, split application |
| `test_cash_out_notes.py` | Cash out note CRUD |
| `test_debt.py` | Debt simplification algorithm |
| `test_integration.py` | End-to-end flow tests |
| `test_members.py` | Ghost member creation, linking, editing |
| `test_notifications.py` | Notification creation and read status |
| `test_payment_parsers.py` | SePay webhook payload parsing and validation |
| `test_payments.py` | Manual payment CRUD, verify, reject |
| `test_recurring.py` | Recurring cash out creation, cron evaluation |
| `test_reports.py` | Summary, monthly, debt report generation |
| `test_reports_router.py` | Report API endpoint tests |
| `test_split_strategies.py` | Equal, custom, percentage split calculations |
| `test_tenant_isolation.py` | Cross-tenant data access prevention |
| `test_tenants.py` | Tenant CRUD, join, leave, invite code |
| `test_transfers.py` | Peer-to-peer transfer CRUD |
| `test_webhook_simulation.py` | Webhook endpoint simulation |
| `test_bank_configs.py` | Bank config CRUD endpoint tests |
| `test_bank_transfer_requests.py` | Bank transfer request flow tests |
| `test_notification_actions.py` | NotificationAction and NotificationMetadata tests |
| `test_payment_review.py` | Payment review/verification flow tests |
| `test_auth_refresh.py` | Token refresh endpoint tests |
| `test_member_name_and_ghost_link.py` | Member name updates and ghost member linking tests |

## For AI Agents

### Working In This Directory
- Run all tests: `uv run pytest` from `backend/` directory.
- Run a single test: `uv run pytest tests/test_cash_outs.py -v`.
- Run with coverage: `uv run pytest --cov=app --cov-report=term-missing`.
- Tests are async and use `@pytest_asyncio.fixture` with `autouse=True` for DB setup/teardown.
- The `conftest.py` replaces `sa.Uuid` with a custom `UUID` type and `JSONB` with `Text` for SQLite compatibility.

### Testing Requirements
- Every new service method or router endpoint must have corresponding test coverage.
- Use the `db_session` fixture for unit-level service tests, `async_client` for integration/router tests.
- Auth helpers: create a user via the auth service, then use `create_token(user.id)` to get a JWT for authenticated requests.
- Test tenant isolation when adding new multi-tenant features (see `test_tenant_isolation.py` for pattern).

### Common Patterns
- **Service-level tests**: Instantiate service directly with `db_session`, call methods, assert on returned data and DB state.
- **Router-level tests**: Use `async_client` with Bearer token, make HTTP requests, assert on status codes and response bodies.
- **Balance tests**: After any operation affecting balances, call `balance.recalculate()` and verify consistency.
- **Factory pattern**: Tests create entities inline (no factory_boy); use `make_uuid()` for random UUIDs.

## Dependencies

### Internal
- `../app/` — Application code under test
- `../app/models/` — Models imported in `conftest.py` for table registration
- `../app/auth/jwt.py` — `create_token` used in test auth helpers

### External
- pytest, pytest-asyncio, pytest-cov
- httpx (AsyncClient for ASGI transport)
- aiosqlite (in-memory SQLite for tests)

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
