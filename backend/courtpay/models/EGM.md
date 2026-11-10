# courtpay/models

## Overview

The SQLAlchemy ORM layer: one module per bounded concern, all sharing the
`Base` declarative base and the `BaseMixin` id/timestamp mixin. The package
deliberately does **not** re-export the model classes — a package that
re-exports its own submodules' contents becomes the hub every model import
goes through, and the submodule that imports back into the package closes a
cycle. Import a model from the module that defines it.

## Interface

- `Base(DeclarativeBase)` — The declarative base every table registers against.
- `BaseMixin` — Supplies `id: UUID` (primary key, `uuid.uuid4` default) and `created_at: datetime` (`server_default=func.now()`). Mixed into every concrete model.
- `PhoneNormalizedMixin` — `@validates("phone")` hook that persists phones in canonical E.164 form; unparseable input collapses to `NULL` rather than storing a half-baked raw value.

### Model modules and their tables

| Module | Classes | Table |
|---|---|---|
| `activity_log.py` | `ActivityLog` | `activity_logs` |
| `agents.py` | `UserApiKey`, `AgentSession`, `TelegramLink`, `TelegramLinkToken` | `user_api_keys`, `agent_sessions`, `telegram_links`, `telegram_link_tokens` |
| `bank_config.py` | `BankConfig` | `bank_configs` |
| `cash_out.py` | `CashOut`, `CashOutLineItem`, `CashOutLineSplit` | `cash_outs`, `cash_out_line_items`, `cash_out_line_splits` |
| `cash_out_note.py` | `CashOutNote` | `cash_out_notes` |
| `event.py` | `Event`, `EventVote` | `events`, `event_votes` |
| `notification.py` | `Notification` | `notifications` |
| `password_reset_token.py` | `PasswordResetToken` | `password_reset_tokens` |
| `payment.py` | `PaymentWebhook` | `payment_webhooks` |
| `recurring_cash_out.py` | `RecurringCashOut` | `recurring_cash_outs` |
| `settlement.py` | `SettlementBatch`, `settlement_batch_transfers` (association table) | `settlement_batches`, `settlement_batch_transfers` |
| `tenant.py` | `Tenant`, `share_token_clauses()` | `tenants` |
| `tenant_member.py` | `TenantMember` | `tenant_members` |
| `tenant_telegram_group.py` | `TenantTelegramGroup`, `TenantGroupLinkToken` | `tenant_telegram_groups`, `tenant_group_link_tokens` |
| `transfer.py` | `Transfer` | `transfers` |
| `user.py` | `User` | `users` |

### Notable members

- `TenantMember` — Membership row: `tenant_id`, `user_id` (NULL for a *ghost* member), `name`, `phone`, `balance`, `role`, `joined_at`, `pin_hash`, `pin_disabled_at`, `auth_version`, `archived_at`, `archived_reason`. Extends `PhoneNormalizedMixin`.
- `User` — Account row: `email`, `password_hash`, `name`, `phone`, bank fields (`bank_bin`, `bank_account_number`, `bank_account_name`), `webhook_secret`, `password_version`, `email_verified_at`, `email_verification_code_hash`, `email_verification_expires_at`, `auth_provider`, `provider_subject`. Extends `PhoneNormalizedMixin`.
- `Transfer` — `remaining_amount` — Outstanding amount on a transfer (`amount - paid_amount`).
- `SettlementBatch` — `remaining_amount` — Sum of the still-outstanding transfers attached to the batch.
- `Tenant.share_token_clauses()` — Both spellings of a share token for a lookup that must match either: Postgres stores the UUID as a native `uuid` (no dashes), SQLite keeps the dashed string it was given.
- `TenantTelegramGroup` — Composite UNIQUE on `(tenant_id, telegram_chat_id)`; the same chat *may* appear against multiple tenants at the DB level, and the application enforces one-tenant-per-chat.
- `EventVote` — `vote_kind` distinguishes attending from declined; `voter_name_snapshot` preserves the name at vote time.

## Invariants

- Every table carries `id` (UUID primary key) and `created_at` (server
  default) through `BaseMixin`.
- **Phones are stored only in canonical E.164.** The `@validates` hook on
  `PhoneNormalizedMixin` is the enforcement point; a value that does not
  parse becomes `NULL`, never a raw string.
- **A member with `user_id IS NULL` is a ghost.** The ghost path
  authenticates with a 6-digit PIN and has no `users` row.
- `TenantMember.auth_version` is bumped on a credential change (PIN reset),
  invalidating outstanding member sessions; `User.password_version` plays
  the same role for real-user sessions.
- `Transfer.paid_amount` never exceeds `Transfer.amount`; the remainder is
  the `remaining_amount`.
- The `models` package imports every model *module* so the ORM registers
  their tables no matter which module a caller imports first — but it
  re-exports only `Base` and `BaseMixin`.
- `Notification.delivery_status` and `Notification.notif_metadata` hold
  JSONB payloads that the notification service owns; other layers read them
  opaquely.

## Side Effects

- Declares tables on `Base.metadata` — importing this package mutates the
  ORM registry, which is what makes `Base.metadata.create_all` in the app
  lifespan work.
- The `@validates("phone")` hook calls `to_e164` from
  `../utils/EGM.md` on every phone assignment (a libphonenumber parse).
- No I/O of its own: no queries, no network, no disk.

## Verification

- Run: `cd backend && uv run pytest`
