# Data Model

One PostgreSQL database, owned by the backend. MCP reads/writes the same
tables through its own ORM; `agents/` and `frontend/` never touch the DB.

## Core tables

| Table | Purpose |
|---|---|
| `users` | account identity (email, hashed password, notify prefs, bank fields) |
| `tenants` | group; `invite_code`, optional `invite_pin`, `share_token` |
| `tenant_members` | membership; `user_id` NULL = ghost, role, `balance`, `pin_hash`, `auth_version`, `archived_at` |
| `cash_outs` + `cash_out_line_items` + `cash_out_line_splits` | expenses and their shares |
| `cash_out_approvals` | close-flow votes |
| `cash_out_notes` | expense comments |
| `transfers` | debts and top-ups (`from_member_id` NULL = top-up), `paid_amount`, `status` |
| `settlement_batches` | one debtor→creditor batch; FIFO over its transfers |
| `events` + `event_votes` | plans and RSVP (`yes`/`no`, unique per event+member) |
| `notifications` | outbox rows with `delivery_status` per channel |
| `notification_action_tokens` | lifecycle of signed `/act` links |
| `recurring_cash_outs` | templates + next run |
| `activity_logs` | audit trail (`action`, `entity_type`, `entity_id`, metadata) |
| `bank_configs`, `telegram_links` | payout targets and chat bindings |

## Relationships and scoping

- Tenant-scoped rows carry `tenant_id`; child rows (`line_items`, `splits`,
  `notes`, `event_votes`) inherit it through the parent.
- `users` and account-level tables are not tenant-scoped — one user can belong
  to several tenants.
- A member's balance is **derived**: completed top-ups + remaining amounts owed
  to them − amounts they owe. `services/members/balance.recalculate` rebuilds
  it after any financial change.
- Soft delete: archiving a member sets `archived_at` and bumps `auth_version`;
  foreign keys keep history.

## Migrations

- Alembic chain: `backend/migrations/versions/` (next revision = highest + 1).
- Fresh database: `python scripts/setup_db.py` (create models, stamp head,
  apply PostgreSQL-only objects such as the settlement partial index and the
  notification `has_pending` trigger). `alembic upgrade head` alone refuses an
  empty schema.
- A schema change lands here first; MCP models must then match the column.
