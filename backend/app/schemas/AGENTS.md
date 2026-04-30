<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# Schemas

## Purpose
Pydantic v2 models for request body validation and response serialization. Each schema module mirrors a domain model and provides `*Create`, `*Update`, and `*Response` variants. Schemas enforce type safety at the API boundary — all incoming data is validated before reaching services, and all outgoing data is serialized consistently.

## Key Files
| File | Description |
|------|-------------|
| `auth.py` | `UserCreate` (email, password, name, phone), `LoginRequest` (email, password), `TokenResponse` (access_token, token_type), `UserResponse`, `TokenRefreshRequest`, `UserBankAccountUpdate`, `UserBankAccountResponse` |
| `tenant.py` | `TenantCreate`, `TenantUpdate`, `TenantResponse`, `JoinTenantRequest` (invite_code) |
| `member.py` | `MemberCreate` (ghost: name, phone), `MemberUpdate`, `MemberResponse` (includes balance, role, user_id) |
| `payment.py` | `PaymentCreate`, `PaymentResponse`, `ParsedPayment` (amount, phone, description, transaction_id, provider) — used by payment parsers |
| `cash_out.py` | `CashOutCreate` (title, category, total_amount, split_type, participant_ids, paid_by), `CashOutUpdate`, `CashOutResponse`, `CashOutParticipantResponse` |
| `cash_out_note.py` | `CashOutNoteCreate` (content, attachment_url), `CashOutNoteResponse` |
| `transfer.py` | `TransferCreate` (from_member_id, to_member_id, amount, description), `TransferResponse`, `DebtSummary` (total_pending_amount, pending_count, progressing_count, my_pending_amount) |
| `recurring.py` | `RecurringCashOutCreate` (title, category, total_amount, split_type, cron_pattern, participant_ids), `RecurringCashOutUpdate`, `RecurringCashOutResponse` |
| `report.py` | `SummaryResponse`, `MonthlyReportResponse`, `DebtResponse`, `ExportResponse` |
| `notification.py` | `NotificationResponse` (includes `notif_metadata` field), `MarkReadRequest` — listing uses `PaginatedResponse` |
| `pagination.py` | `PaginationParams` (page/page_size query params), `PaginatedResponse[T]` (generic paginated response with items/total/page/pages), `PaginatedData` alias |
| `bank_config.py` | `BankConfigCreate`, `BankConfigUpdate`, `BankConfigResponse`, `BankOption` (bank dropdown data) |
| `__init__.py` | Re-exports commonly used schemas |

## For AI Agents

### Working In This Directory
- Use Pydantic v2 `BaseModel` with `model_config = ConfigDict(from_attributes=True)` for ORM model conversion.
- Naming convention: `*Create` for POST bodies, `*Update` for PATCH/PUT bodies (fields optional), `*Response` for GET responses.
- All monetary fields are `int` (VND). Never use `float` or `Decimal` in schemas.
- UUID fields use `uuid.UUID` type.
- Datetime fields use `datetime` type.

### Testing Requirements
- Schemas are validated implicitly through router tests. No separate schema tests needed unless custom validators are added.
- When adding a new field, ensure both the Create and Response schemas are updated.

### Common Patterns
- **Create schema**: All required fields, no `id` or `created_at`.
- **Response schema**: Includes `id: uuid.UUID` and `created_at: datetime` from `BaseMixin`.
- **ORM conversion**: `ResponseSchema.model_validate(orm_instance)` with `from_attributes=True`.
- **Optional fields in Update**: Use `Field(default=None)` for partial updates.

## Dependencies

### Internal
- `../models/` — ORM models that Response schemas map to
- `../routers/` — Consumers of Create/Update schemas, producers of Response schemas

### External
- pydantic (BaseModel, ConfigDict, Field)

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
