# courtpay/schemas

## Overview

The Pydantic request/response contracts of the API. Naming follows the
`*Create` / `*Update` / `*Response` convention; request schemas validate at
the router boundary, response schemas shape what the client receives. A
handful of schemas carry behaviour of their own — the phone normaliser, the
line-item and split validators, and the generic paginated envelope.

## Interface

### `pagination.py`

- `PaginationParams` — `page` / `page_size` query parameters.
- `PaginatedResponse[T]` — Generic envelope with `items`, `total`, `page`, `page_size`, `pages`. Classmethod `create(items, total, page, page_size)` computes `pages` as `ceil(total / page_size)` (0 when `page_size` is 0).
- `PaginatedData` — Alias of `PaginatedResponse` kept for naming compatibility.

### `auth.py`

- `RegisterRequest`, `SendCodeRequest`, `VerifyCodeRequest`, `ResendCodeRequest`, `EmailDispatchResponse`
- `LoginRequest`, `AuthResponse`, `TokenRefreshRequest`, `GhostLoginRequest`
- `ForgotPasswordRequest`, `ResetPasswordRequest`, `ChangePasswordRequest`, `MessageResponse`
- `UserResponse`, `UserBankAccountUpdate`, `UserBankAccountResponse`, `UserWebhookSecretResponse`
- `GhostLoginRequest` — PIN-based auth for any active tenant member (ghost or linked). `share_token` is a contract check, not a re-verification.

### `cash_out.py`

- `CashOutLineItemCreate` — with `validate_participants` (a line item must name at least one participant, and no participant twice). The schema does not check that a participant belongs to the tenant; the cash-out service does.
- `CashOutLineSplitResponse`, `CashOutLineItemResponse`, `CashOutCreate` — with `validate_line_items`.
- `CashOutValidateRequest`, `CashOutValidateShare`, `CashOutValidateLineItem`, `CashOutValidateResponse` — the dry-run contract; `valid` is false when errors exist.
- `CashOutUpdate`, `CashOutResponse`, `CashOutMemberShareResponse`, `CashOutTransferOwnership`.

### `member.py`

- `MemberCreate` — Admin-initiated member creation. Omitting `user_id` creates a *ghost* member.
- `MemberCreateResponse` — Carries `pin`: the plaintext PIN, returned **once** for a member created without an account. The database only ever stores the bcrypt hash.
- `MemberUpdate`, `MemberResolveResponse`, `MemberResponse`.
- `SetPinRequest` — `pin` is the six-digit PIN; `current_pin` is required when the member already has one (changing a credential requires knowing the old one).
- `ResetPinResponse` — Admin-initiated PIN reset; the plaintext PIN is returned once for out-of-band delivery.

### `tenant.py`

- `TenantCreate`, `TenantJoin`, `TenantSetPin`, `TenantUpdate`, `TenantResponse`.
- `TenantListResponse` — `invite_code` is intentionally omitted: anyone who can list tenants would otherwise see every tenant's invite code. Use the single-tenant GET for `invite_code`.

### `payment.py`

- `ParsedPayment`, `PaymentCreate`, `PaymentVerify`, `PaymentResponse`, `BankTransferQRRequest`, `BankTransferQRResponse`.

### `event.py`

- `EventCreate`, `EventUpdate`, `EventVoteRequest`, `EventVoteResponse`, `EventListResponse`, `EventDetailResponse`, `EventConvertRequest`, `EventConvertResponse`, `EventPublicView`, `EventMemberRosterItem`, `EventMemberRosterResponse`.
- `EventMemberRosterItem` — `vote_kind` is null when the member has not voted; otherwise it is the cast RSVP. `voted_at` mirrors the same null semantics.

### `settlement.py`

- `SettlementCreateRequest`, `SettlementConfirmRequest`, `DebtPairResponse`, `TransferInPair`, `SettlementBatchResponse`, `SettlementQrResponse`, `NetDebtPairResponse`, `AllPairsResponse`, `BulkCreateRequest`.
- `AllPairsResponse` — `owed` are the pairs where the member is the debtor; `owed_by` the pairs where the member is the creditor.

### `recurring.py`

- `RecurringCashOutLineItemCreate`, `RecurringCashOutLineItemResponse`, `RecurringCashOutCreate`, `RecurringCashOutUpdate`, `RecurringCashOutResponse`, `CashOutFromRecurringResponse`.

### `report.py`

- `CategorySummary`, `ReportSummary`, `DebtEntry`, `MonthlyBreakdown`, `ExportResponse`.

### Other modules

- `agents.py` — `AgentSessionBase`, `AgentSessionCreate`, `AgentSessionUpdate`, `AgentSessionResponse`, `AgentSessionListResponse`.
- `bank_config.py` — `BankConfigCreate`, `BankConfigUpdate`, `BankConfigResponse`, `BankOption`.
- `cash_out_note.py` — `NoteCreate`, `NoteResponse`.
- `debt.py` — `NetDebtPair` — a pairwise net debt between two members; `net_amount` is always positive, meaning `from_member` owes `to_member` that amount.
- `notification.py` — `NotificationResponse`.
- `phone.py` — `_normalize_phone(value)` — a `BeforeValidator` hook for Pydantic phone fields.
- `tenant_telegram_group.py` — `TenantGroupLinkTokenResponse`, `TenantTelegramGroupResponse`.
- `transfer.py` — `TransferCreate`, `TransferUpdate` (only the set fields change), `TransferResponse` (with `model_validate`), `DebtSummary`.

## Invariants

- **Request schemas are the only place a phone is normalized.** The
  `_normalize_phone` `BeforeValidator` canonicalizes incoming phones to
  E.164 at the router boundary, so every downstream service and model
  receives the same shape.
- **The phone normaliser is silent on invalid input.** Empty / `None` /
  unparseable values collapse to `NULL` — no 422. This is a deliberate
  security choice: rejecting an unparseable phone would turn the field into
  an account-existence oracle.
- **A plaintext PIN exists only in a response body, once.** `MemberCreateResponse.pin`
  and `ResetPinResponse.pin` are the only surfaces that ever carry it; the
  database stores only the bcrypt hash.
- **`invite_code` never appears in a list response.** It is exposed only by
  the single-tenant GET.
- `PaginatedResponse.pages` is derived, never supplied by a client.
- `CashOutCreate` requires at least one line item and takes no participant
  list of its own; the cash-out service rejects a draft whose line-item
  participants are not active members of the tenant, and
  `CashOutValidateResponse` reports that same class of problem without
  writing.
- A `TransferUpdate` is partial — a field that is absent is left unchanged.

## Side Effects

- Validation only. No database, network or disk access.
- `_normalize_phone` calls the libphonenumber parser through
  `../utils/EGM.md`.

## Verification

- Run: `cd backend && uv run pytest`
