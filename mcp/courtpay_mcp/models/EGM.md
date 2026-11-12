# Models

## Overview

SQLAlchemy 2.0 ORM models for the badminton court management schema. Every model
inherits from `Base` (a `DeclarativeBase`) and `BaseMixin`, which supplies a
UUID primary key and a server-generated `created_at`. The models are declared to
match the backend (`backend/app/models`) schema exactly — table names, column
names, and foreign keys are shared with the REST API and the PostgreSQL
database.

The package `__init__.py` imports every model module so that ORM table
registration happens regardless of which module a caller imports first. Import
model classes from the module that defines them (`courtpay_mcp.models.transfer.Transfer`),
not from the package root.

## Interface

- `Base` (`models/base.py`) — `DeclarativeBase` subclass; the metadata root for every table.
- `BaseMixin` (`models/base.py`) — mixin providing `id` (UUID primary key) and `created_at`.
- `Tenant` (`models/tenant.py`) — table `tenants`; `name`, unique indexed `invite_code`, optional unique `share_token`.
- `User` (`models/user.py`) — table `users`; unique indexed `email`, `password_hash`, `name`, optional `phone`, and the bank fields `bank_bin`, `bank_account_number`, `bank_account_name`.
- `TenantMember` (`models/tenant_member.py`) — table `tenant_members`; `tenant_id` FK, optional `user_id` FK, `name`, optional `phone`, `balance`, `role`, `joined_at`.
- `ActivityLog` (`models/activity_log.py`) — table `activity_logs`; `tenant_id`, `member_id`, `action`, `entity_type`, `entity_id`, JSON `changes`.
- `BankConfig` (`models/bank_config.py`) — table `bank_configs`; `tenant_id`, `bank_bin`, `bank_name`, `bank_short_name`, `bank_account_number`, `bank_account_name`, `is_default`, optional `label`.
- `CashOut` (`models/cash_out.py`) — table `cash_outs`; the shared expense root with `tenant_id` FK, `created_by` FK, `paid_by` FK, `title`, `category`, `total_amount`, `discount_amount`, `status`, `notes`, `closed_at`.
- `CashOutLineItem` (`models/cash_out.py`) — table `cash_out_line_items`; invoice-style line with `cash_out_id` FK, `description`, `quantity`, `unit_price`, `discount_amount`, `amount`, `sort_order`.
- `CashOutLineSplit` (`models/cash_out.py`) — table `cash_out_line_splits`; per-member allocation of a line item via `cash_out_line_item_id` FK, `member_id` FK and `share_amount`.
- `CashOutNote` (`models/cash_out_note.py`) — table `cash_out_notes`; `cash_out_id`, `author_member_id`, `content`, optional `attachment_url`.
- `Event` (`models/event.py`) — table `events`; RSVP/plan event with `tenant_id` FK, `title`, `description`, `start_time`, `end_time`, `location`, `created_by_member_id` FK, `host_paid_by_member_id` FK, `status`, `voting_closed_at`, `converted_at`, `cash_out_id` FK.
- `EventVote` (`models/event.py`) — table `event_votes`; one row per voter with `event_id` FK, `voter_member_id` FK, `vote_kind` (`yes` / `no` RSVP answer), `voter_name_snapshot`, optional `voter_user_id`, `voted_at`.
- `Notification` (`models/notification.py`) — table `notifications`; `tenant_id` FK, `member_id` FK, `type`, `title`, `message`, JSON `notif_metadata`, `is_read`.
- `RecurringCashOut` (`models/recurring_cash_out.py`) — table `recurring_cash_outs`; template with `tenant_id` FK, `created_by` FK, `paid_by` FK, `title`, `category`, `total_amount`, `discount_amount`, JSON `line_items`, `cron_pattern`, `next_run`, `is_active`.
- `SettlementBatch` (`models/settlement.py`) — table `settlement_batches`; `tenant_id` FK, `from_member_id` FK, `to_member_id` FK, `total_amount`, `transfer_count`, `status`, optional `bank_config_id`, `paid_at`, `created_by` FK, plus the `transfers` relationship.
- `settlement_batch_transfers` (`models/settlement.py`) — association table linking `settlement_batches` to `transfers` (both `CASCADE` on delete).
- `Transfer` (`models/transfer.py`) — table `transfers`; money movement with `tenant_id` FK, optional `cash_out_id` FK, `from_member_id` FK (nullable — a top-up has no sender), `to_member_id` FK, `amount`, `paid_amount`, `description`, `created_by` FK, `status`, `settlement_method`, `source`, `completed_at`, optional `verified_by` FK, optional `settled_by_webhook_id`, optional `split_id`.

## Invariants

- Every table name, column name, and foreign key target must stay identical to the backend schema; the MCP server reads and writes the same tables as the REST API.
- All monetary values are integers in VND — no floats, no rounding.
- `Balance` on `TenantMember` is a derived cache. It is only correct after `services.balance.recalculate` runs; never treat it as an authoritative ledger.
- `CashOut.status` moves `open` → `closed`; a closed cash out can also move to `cancelled` (`cancel_expense`) or back to `open` (`reopen_expense`). `Transfer.status` moves `pending` → `progressing` → `completed` / `rejected`, and `cancelled` is written when a pending settlement transfer is withdrawn (`_expense_update.py`) or a stale settlement batch is replaced (`_settlement_batches.py`). `partially_paid` is a live status: it marks a transfer whose `paid_amount` is below its `amount`, and the settlement paths treat it as outstanding debt of `amount - paid_amount`.
- `CashOutLineItem` rows cascade-delete with their `CashOut`; `CashOutLineSplit` rows cascade-delete with their line item.
- `Transfer.split_id` is nullable and set to `NULL` on delete of the referenced split — a transfer outlives the split it came from.
- `Tenant.invite_code` and `Tenant.share_token` are unique and indexed.
- `BaseMixin.id` defaults to a client-generated `uuid.uuid4`; `created_at` uses the database `now()` server default.

## Side Effects

- Reads and writes the PostgreSQL database through the shared async engine.
- Importing the package registers every table on `Base.metadata` — an ORM configuration side effect that happens at import time.
- Foreign keys create implicit row dependencies in the database; deleting a tenant member or cash out can cascade into dependent rows.

## Verification

- Run: `cd mcp && uv run pytest`
