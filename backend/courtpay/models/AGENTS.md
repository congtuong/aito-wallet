<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# Models

## Purpose
SQLAlchemy ORM models defining the database schema for the Badminton Fee Management system. All models inherit from `Base` (DeclarativeBase) and `BaseMixin` (UUID primary key + `created_at` timestamp). Models are multi-tenant: every entity includes a `tenant_id` foreign key. Monetary values are stored as VND integers. Models use SQLAlchemy 2.0 `Mapped` type annotations with `mapped_column`.

## Key Files
| File | Description |
|------|-------------|
| `base.py` | `Base` (DeclarativeBase) and `BaseMixin` (id UUID PK via `uuid.uuid4`, `created_at` with `server_default=func.now()`) |
| `user.py` | `User` model — email, password_hash, name, phone. Global (no tenant_id) |
| `tenant.py` | `Tenant` model — name, invite_code, webhook_secret. Root entity for multi-tenancy |
| `tenant_member.py` | `TenantMember` model — tenant_id FK, user_id FK (nullable for ghost members), name, phone, balance (VND int), role enum (owner/member). Ghost members have no linked user |
| `payment.py` | `Payment` model — tenant_id, member_id, amount, source enum (manual/sepay), status enum (pending/verified/rejected), verified_by, transaction_id, provider, raw_payload (JSONB), description |
| `cash_out.py` | `CashOut` model — tenant_id, title, category enum, total_amount, split_type enum (equal/custom/percentage), status enum (open/closed/cancelled), paid_by, created_by. `CashOutParticipant` model — cash_out_id FK, member_id, share_amount |
| `transfer.py` | `Transfer` model — tenant_id, from_member_id, to_member_id, amount, description |
| `recurring_cash_out.py` | `RecurringCashOut` model — tenant_id, title, category, total_amount, split_type, cron_pattern, next_run, is_active, participant_ids (JSONB array), created_by |
| `cash_out_note.py` | `CashOutNote` model — cash_out_id FK, author_member_id, content, attachment_url |
| `activity_log.py` | `ActivityLog` model — tenant_id, member_id, action, entity_type, entity_id, changes (JSONB) |
| `notification.py` | `Notification` model — tenant_id, member_id, type, title, message, is_read, notif_metadata (JSONB) |
| `agents.py` | 4 models: `UserApiKey` (user-provided LLM API keys with provider/name/key), `AgentSession` (AI chat session history with messages JSONB), `TelegramLink` (user-Telegram account link with chat_id), `TelegramLinkToken` (temporary token for Telegram linking with expiry) |
| `bank_config.py` | `BankConfig` model — tenant bank account config with bank_bin, bank_name, bank_short_name, bank_account_number, bank_account_name, is_default, optional label |
| `__init__.py` | Exports `Base`/`BaseMixin` only. The model classes live in their own modules — import a model from the module that defines it. |

## For AI Agents

### Working In This Directory
- All models must be registered with `Base` by being imported. `main.py` imports
  each model *module* to ensure table creation. The package itself does not
  re-export the classes: a package that imports its own submodules, while
  those submodules import back into the package, is an import cycle.
- Use `Mapped[type]` with `mapped_column` for all column definitions (SQLAlchemy 2.0 style).
- UUID columns use `sa.Uuid` type (PostgreSQL native). Tests replace this with a custom `UUID` type for SQLite.
- JSONB columns (raw_payload, participant_ids, changes, notif_metadata, messages) use `sqlalchemy.dialects.postgresql.JSONB`.
- Enum-like fields use Python `str` type with documented enum values (not SQLAlchemy Enum).

### Testing Requirements
- When adding a new model, ensure it is imported in `main.py` and in `tests/conftest.py` `setup_db` fixture.
- New models with JSONB columns must be handled in `conftest.py` where JSONB is replaced with `Text` for SQLite.

### Common Patterns
- **BaseMixin inheritance**: `class MyModel(Base, BaseMixin):` — provides `id` (UUID) and `created_at` (DateTime).
- **Foreign keys**: Use `ForeignKey("table_name.column")` with `mapped_column`.
- **Multi-tenancy**: All domain models (except User) include `tenant_id: Mapped[uuid.UUID]` with `ForeignKey("tenants.id")`.
- **Monetary values**: Always `Mapped[int]` — VND has no decimal places.

## Dependencies

### Internal
- `../base.py` — `Base` and `BaseMixin` base classes
- `../../config.py` — Settings (used indirectly via database engine)

### External
- sqlalchemy (ORM, AsyncSession, Mapped, mapped_column)

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
