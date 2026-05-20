<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-05-18 -->

# Tests

## Purpose
Pytest-based backend test suite for CourtPay. It covers authentication, refresh, tenants, members, ghost-member linking, cash outs, notes, payments, payment review, bank configs, settlements, notifications, reports, recurring flows, security checks, tenant isolation, and integration behavior.

## Key Files
| File | Description |
|------|-------------|
| `conftest.py` | Shared fixtures, DB overrides, ASGI client setup, and SQLite compatibility shims |
| `test_auth.py` | Registration and login coverage |
| `test_auth_refresh.py` | Refresh-token/API refresh behavior |
| `test_members.py` | Member and ghost-member behaviors |
| `test_member_name_and_ghost_link.py` | Ghost-linking and member-name regression coverage |
| `test_tenants.py` | Tenant creation, membership, and invite-code flows |
| `test_balance.py` | Balance calculation coverage |
| `test_balance_consistency.py` | Cross-flow balance invariants |
| `test_debt.py` | Debt simplification/report logic |
| `test_split_strategies.py` | Equal/custom/percentage split-strategy coverage |
| `test_cash_outs.py` | Cash-out domain behavior |
| `test_cash_outs_router.py` | Cash-out API behavior |
| `test_cash_out_notes.py` | Cash-out note behavior |
| `test_payments.py` | Payment domain and API behavior |
| `test_payment_review.py` | Payment review flow coverage |
| `test_payment_parsers.py` | Payment parser behavior |
| `test_bank_configs.py` | Bank-config API behavior |
| `test_bank_transfer_requests.py` | Bank-transfer request flows |
| `test_transfers.py` | Transfer behavior |
| `test_settlements.py` | Settlement flow behavior |
| `test_notifications.py` | Notification behavior |
| `test_notification_actions.py` | Notification action metadata/behavior |
| `test_global_notifications.py` | Global notification API behavior |
| `test_global_notification_actions.py` | Global notification action handling |
| `test_reports.py` | Report generation behavior |
| `test_reports_router.py` | Report API behavior |
| `test_recurring.py` | Recurring CRUD behavior |
| `test_recurring_runner.py` | Runner/execution behavior for recurring flows |
| `test_rbac_router.py` | Role/permission router coverage |
| `test_webhook_simulation.py` | Webhook end-to-end simulation |
| `test_security_audit.py` | Security-focused regression checks |
| `test_tenant_isolation.py` | Multi-tenant access isolation checks |
| `test_integration.py` | End-to-end backend scenarios |

## For AI Agents

### Working In This Directory
- Run all tests with `uv run pytest` from `backend/`.
- Use targeted file runs while iterating, then broaden as needed.
- The suite uses SQLite-friendly overrides, so Postgres-only assumptions in tests need extra care.
- This directory mixes domain, router, integration, and security coverage.

### Testing Requirements
- Add or update tests for every backend contract or rule change.
- Prefer router tests for API behavior and direct service tests for domain logic.
- Keep ghost-member, auth, and tenant-isolation scenarios covered when touching those boundaries.

### Common Patterns
- **`async_client` for API tests**
- **`db_session` for service-level tests**
- **Inline entity setup instead of heavy factories**
- **Dedicated regression tests for security and isolation concerns**

## Dependencies

### Internal
- `../app/` — backend application code under test
- `../app/auth/jwt.py` — token helpers used by test auth flows
- `../app/models/` — ORM metadata imported during setup

### External
- pytest
- pytest-asyncio
- httpx
- aiosqlite
- pytest-cov

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
