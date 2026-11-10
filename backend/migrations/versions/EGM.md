# backend/migrations/versions

## Overview

The numbered Alembic revision scripts — the history of the schema. Each
file defines an `upgrade()` and a `downgrade()` and declares its
`revision` id and its `down_revision`.

The chain is **not** a single linear sequence: the history contains
parallel branches that are merged back together, so the numeric prefix of a
filename is *not* the order in which Alembic applies the revisions. The
`down_revision` field is the authoritative ordering; several revisions
declare a tuple of parents (a merge point).

The current head is `040_constant_column_defaults`.

## Interface

Every revision module exposes:

- `upgrade() -> None` — apply the schema change.
- `downgrade() -> None` — revert it.

Plus the Alembic metadata: `revision`, `down_revision`, `branch_labels`,
`depends_on`.

### The chain, in Alembic order

| File | Revision id | Revises |
|---|---|---|
| `001_add_cash_out_line_items.py` | `001_add_cash_out_line_items` | — (base) |
| `002_refactor_cash_out_splits_to_line_level.py` | `002_refactor_cash_out_splits_to_line_level` | `001_add_cash_out_line_items` |
| `003_add_user_bank_accounts_and_transfer_requests.py` | `003_add_user_bank_accounts_and_transfer_requests` | `002_refactor_cash_out_splits_to_line_level` |
| `004_refactor_payments_into_webhooks_and_transfers.py` | `004_refactor_payments_into_webhooks_and_transfers` | `003_add_user_bank_accounts_and_transfer_requests` |
| `005_merge_payments_into_transfers.py` | `005_merge_payments_into_transfers` | `004_refactor_payments_into_webhooks_and_transfers` |
| `006_add_split_id_to_transfers.py` | `006_add_split_id_to_transfers` | `005_merge_payments_into_transfers` |
| `007_add_bank_config_table.py` | `007_add_bank_config_table` | `006_add_split_id_to_transfers` |
| `023_add_agent_tables.py` | `023_add_agent_tables` | `007_add_bank_config_table` |
| `024_add_telegram_link_tokens_table.py` | `024_add_telegram_link_tokens_table` | `023_add_agent_tables` |
| `025_add_pin_to_tenant_members.py` | `025_add_pin_to_tenant_members` | `024_add_telegram_link_tokens_table` |
| `026_add_notif_metadata_to_notifications.py` | `026_add_notif_metadata_to_notifications` | `025_add_pin_to_tenant_members` |
| `008_add_multi_tenant_telegram_fields.py` | `008_multi_tenant_tg` | `026_add_notif_metadata_to_notifications` |
| `009_add_settlement_batches.py` | `009_settlement_batches` | `008_multi_tenant_tg` |
| `010_add_settlement_paid_amount.py` | `010_add_settlement_paid_amount` | `009_settlement_batches` |
| `011_webhook_user_based.py` | `011_webhook_user_based` | `010_add_settlement_paid_amount` |
| `012_add_tenant_invite_pin.py` | `012_add_tenant_invite_pin` | `011_webhook_user_based` |
| `013_add_password_reset_tokens.py` | `013_add_password_reset_tokens` | `012_add_tenant_invite_pin` |
| `014_add_external_session_key_to_agent_sessions.py` | `014_agent_session_external_key` | merge of `024_add_telegram_link_tokens_table` + `013_add_password_reset_tokens` |
| `015_add_cash_out_discounts.py` | `015_add_cash_out_discounts` | `014_agent_session_external_key` |
| `027_add_transfer_paid_amount.py` | `027_add_transfer_paid_amount` | `015_add_cash_out_discounts` |
| `028_set_null_on_cashout_delete.py` | `028_set_null_on_cashout_delete` | `027_add_transfer_paid_amount` |
| `029_settlement_unique_pending_pair.py` | `029_settlement_unique_pending_pair` | `028_set_null_on_cashout_delete` |
| `016_add_events_tables.py` | `016_add_events_tables` | merge of `015_add_cash_out_discounts` + `029_settlement_unique_pending_pair` |
| `017_replace_event_date_with_start_end.py` | `017_replace_event_date` | `016_add_events_tables` |
| `018_add_tenant_share_token.py` | `018_add_tenant_share_token` | `017_replace_event_date` |
| `019_add_tenant_telegram_groups.py` | `019_add_tenant_telegram_groups` | `018_add_tenant_share_token` |
| `020_archived_at_and_fk_set_null.py` | `020_archived_at_and_fk_set_null` | `029_settlement_unique_pending_pair` |
| `021_member_search_indexes.py` | `021_member_search_indexes` | `020_archived_at_and_fk_set_null` |
| `022_add_used_at_to_telegram_link_tokens.py` | `022_add_used_at` | merge of `019_add_tenant_telegram_groups` + `021_member_search_indexes` |
| `030_agent_profile_cols.py` | `030_agent_profile_cols` | merge of `029_settlement_unique_pending_pair` + `022_add_used_at` |
| `031_event_vote_kind.py` | `031_event_vote_kind` | `030_agent_profile_cols` |
| `032_fix_vote_user_fk.py` | `032_fix_vote_user_fk` | `031_event_vote_kind` |
| `033_notification_delivery_status.py` | `033_notification_delivery_status` | `032_fix_vote_user_fk` |
| `034_phone_e164_check.py` | `034_phone_e164_check` | `033_notification_delivery_status` |
| `035_drop_ghost_pathway.py` | `035_drop_ghost_pathway` | `034_phone_e164_check` |
| `036_user_email_verification.py` | `036_user_email_verification` | `035_drop_ghost_pathway` |
| `037_ghost_restore.py` | `037_ghost_restore` | `036_user_email_verification` |
| `038_unique_member_phone.py` | `038_unique_member_phone` | `037_ghost_restore` |

### What each revision changes

- `001` — Create the `cash_out_line_items` table.
- `002` — Move the splits from the cash-out to the line item. **Destructive:** it deletes the existing `cash_out_notes`, `recurring_cash_outs`, `cash_out_line_items` and `cash_outs` rows before creating the new tables.
- `003` — Add `users.bank_bin` and the user's bank-account columns, plus the transfer-request table.
- `004` — Split payments into the `manual_payments` and `payment_webhooks` tables.
- `005` — Merge the payments into the transfers: add `transfers.source` and `transfers.verified_by`, and rebuild the table so `from_member_id` is nullable. (`transfers.paid_amount` arrives later, in `027`.)
- `006` — Add `transfers.split_id` and its index.
- `007` — Create the `bank_configs` table.
- `023` — Create the agent tables (`agent_sessions`, the API-key table and the Telegram-link tables).
- `024` — Create the `telegram_link_tokens` table.
- `025` — Add `tenant_members.pin`.
- `026` — Add `notifications.notif_metadata`.
- `008` — Add the multi-tenant Telegram context columns: `telegram_links.active_tenant_id`, `telegram_links.active_session_id` (with indexes) and `agent_sessions.name`.
- `009` — Create the `settlement_batches` table and its indexes.
- `010` — Add `settlement_batches.paid_amount`.
- `011` — Move the webhook secret from the tenant to the user: add `users.webhook_secret`, copy the owner's tenant secret across, make `payment_webhooks.tenant_id` nullable, then drop `tenants.webhook_secret`. Every step is guarded by an `information_schema` check, so it is idempotent.
- `012` — Add `tenants.invite_pin`.
- `013` — Add the `password_reset_tokens` table, add `users.password_version`, and drop the server default on the version columns.
- `014` — Add `agent_sessions.external_session_key` and its index.
- `015` — Add the discount columns to `cash_outs`, `cash_out_line_items` and `recurring_cash_outs`.
- `027` — Add `transfers.paid_amount`.
- `028` — Recreate the cash-out foreign keys with `ON DELETE SET NULL`.
- `029` — Add the `uq_settlement_batches_pending_pair` unique index (a pending batch per member pair).
- `016` — Create the `events` and `event_votes` tables and their indexes.
- `017` — Replace `events.event_date` with `start_time` / `end_time`, copying the old value into `start_time`.
- `018` — Add `tenants.share_token` with a unique index, backfilling the existing rows.
- `019` — Create the `tenant_telegram_groups` and `tenant_group_link_tokens` tables.
- `020` — Add `tenant_members.archived_at` and `tenant_members.archived_reason`, plus the null-on-delete foreign keys.
- `021` — Add the member-search indexes: the `(tenant_id, archived_at)` composite, the phone index, the activity-timeline composite, and — on PostgreSQL only — a `pg_trgm` GIN index on the member name.
- `022` — Add `telegram_link_tokens.used_at` and its index.
- `030` — Recreate the `user_skill_profiles` table (owned by the separate agents service, so it has no model here) so that it carries the `profile` / `profile_version` columns; the revision refuses to run if the table holds rows. For `agent_sessions` it adds `external_session_key` — which `014` already added — and its two indexes, skipping what is already present.
- `031` — Add `event_votes.vote_kind` and its index.
- `032` — Recreate the event-vote user foreign key.
- `033` — Add `notifications.delivery_status` (JSONB) and `notifications.has_pending`, backfill `has_pending`, and install the trigger that keeps it in sync.
- `034` — Add the E.164 `CHECK` constraints to `users.phone` and `tenant_members.phone`.
- `035` — Drop the ghost pathway: drop the `pin` and `voter_kind` columns and make `tenant_members.user_id` non-nullable.
- `036` — Make `users.password_hash` nullable and add `email_verified_at`, `email_verification_code_hash`, `email_verification_expires_at`, `auth_provider` and `provider_subject`, with the matching indexes and the unique constraint on the OAuth identity.
- `037` — Restore the ghost pathway: make `tenant_members.user_id` nullable again and add `pin_hash`, `pin_disabled_at` and `auth_version`.
- `038` — Add the partial unique index `uq_tenant_members_tenant_phone` on `(tenant_id, phone)` for members. It is a partial index, not a table constraint: archived members (`archived_at IS NOT NULL`) and rows with a NULL phone are exempt.

## Invariants

- **`down_revision` is the authoritative ordering.** The numeric filename
  prefix is *not* the apply order — the history branches and merges. Never
  infer the order from the file name.
- **A merge revision declares a tuple of parents.** `014`, `016`, `022` and
  `030` each merge two branches; their `downgrade()` must restore both
  parents' state.
- **The chain has exactly one head**, `038_unique_member_phone`.
- **A revision that adds a column or an index must tolerate it already
  existing.** The app can create tables from the ORM metadata in some
  environments, so a migration can run against a partially-updated schema.
  Use `existing_columns` / `existing_indexes` from
  `../migration_helpers.py` (as `030` does), or an explicit
  `information_schema` check (as `011` does), rather than assuming a clean
  slate.
- **Data migrations must be idempotent.** Re-running a partially applied
  revision must not double-apply or corrupt rows — `011` and `021` both
  guard their steps explicitly.
- **PostgreSQL-only features degrade gracefully.** `021` creates the
  `pg_trgm` extension and the trigram index only on PostgreSQL, so the
  migration still succeeds on other dialects.
- **Some revisions are destructive and cannot be undone with data.** `002`
  deletes the cash-out rows outright; `017` drops `event_date`; `028` and
  `032` recreate foreign keys. Their `downgrade()` restores the *schema*,
  not the dropped data.

## Side Effects

- Executes DDL (and, where present, DML) against the configured PostgreSQL
  database when Alembic runs.
- Constraints and indexes are created on the live tables, which locks the
  affected tables for the duration of the migration.
- `021` may install the `pg_trgm` PostgreSQL extension.
- `033` installs a database trigger and a PL/pgSQL function.
- No application-level network or file access beyond the database
  connection.

## Verification

- Run: `cd backend && uv run pytest`
- Apply the chain: `cd backend && uv run alembic upgrade head`
