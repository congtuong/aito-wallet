<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# Payments Service

## Purpose
Manages payment records including manual entry and automated webhook processing. Uses the Strategy pattern via the `PaymentParser` protocol to support multiple payment providers. The SePay parser handles webhook payloads from the SePay payment gateway, extracting amount, phone number, and transaction details. The service also handles payment verification and rejection workflows.

## Key Files
| File | Description |
|------|-------------|
| `service.py` | `PaymentService` — manual payment CRUD, webhook processing (validate payload, parse, match to member by phone, create payment record), verify/reject workflows. Updates member balance after verification |
| `protocols.py` | `PaymentParser` protocol — `parse(payload: dict) -> ParsedPayment` and `validate(payload: dict, secret: str) -> bool`. Abstracts payment provider webhook parsing |
| `sepay.py` | `SePayParser` — parses SePay webhook payloads. Extracts amount (int), phone from content (9-11 digit string), transaction_id, description. Validates required fields (amount, transaction_id). Validates webhook secret by comparing payload secret to expected value |
| `bankqr.py` | Bank QR code generation for payment requests |
| `routes.py` | The FastAPI router for this service — the HTTP surface of `PaymentService`. `courtpay/routers/payments.py` re-exports it as a shim |
| `__init__.py` | Package init |

## For AI Agents

### Working In This Directory
- **Webhook flow**: Router receives POST -> service validates secret via parser -> parses payload -> matches phone to TenantMember -> creates Payment with status "pending" or "verified".
- **SePay phone extraction**: Scans `content` field for digit strings of length 9-11 to identify payer phone number.
- **Manual payments**: Created with `source="manual"` and `status="pending"`. Require separate verify action.
- **Verification**: Sets `status="verified"`, records `verified_by`, and triggers balance recalculation.

### Testing Requirements
- Test SePay parser with valid/invalid payloads, missing fields, phone extraction edge cases.
- Test payment CRUD, verify/reject workflows.
- Test webhook validation with correct and incorrect secrets.
- See `tests/test_payments.py`, `tests/test_payment_parsers.py`, `tests/test_webhook_simulation.py`.

### Common Patterns
- **Parser selection**: `parser = {"sepay": SePayParser}.get(provider)` — instantiate based on provider path parameter.
- **Member matching**: After parsing, query `TenantMember` by phone to find the payer.
- **Balance update**: Call `recalculate(session, member_id)` after payment verification.

## Dependencies

### Internal
- `../../models/payment.py` — `Payment` model
- `../../models/tenant_member.py` — `TenantMember` model (for phone matching)
- `../../schemas/payment.py` — `ParsedPayment` schema
- `../members/balance.py` — `recalculate()` for balance updates
- `../../shared/repository.py` — `SQLAlchemyRepository`
- `../../shared/activity.py` — `log_activity()`

### External
- sqlalchemy (AsyncSession)
- uuid

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
