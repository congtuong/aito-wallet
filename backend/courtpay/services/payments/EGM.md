# courtpay/services/payments

> Domain rules: `docs/domain/money.md`. This file owns this package's symbols
> and local traps only.

## Overview

Everything about money arriving: manual payment recording, the bank
webhook ingestion, the payment-review flow, and the VietQR bank-transfer QR
the payer shares. The service is assembled from mixins — webhook handling,
manual recording, reviews, and QR generation — over a shared `PaymentService`.

## Interface

### `service.py`

- `PaymentService(PaymentWebhooksMixin, PaymentManualMixin, PaymentReviewsMixin, PaymentQrMixin)`
  - `list_payments(...)` — paginated list of a tenant's payments.

### `routes.py` — router prefix `/api/tenants/{tenant_id}/payments`, tag `payments`

- `POST /api/tenants/{tenant_id}/payments` → `PaymentResponse` (201).
- `GET /api/tenants/{tenant_id}/payments` → `PaginatedResponse[PaymentResponse]`.
- `PATCH /api/tenants/{tenant_id}/payments/{payment_id}` → `PaymentResponse`.
- `POST /api/tenants/{tenant_id}/payments/bank-transfer-requests` → `BankTransferQRResponse` (201) — generate the bank QR for a pending bank transfer. Stateless: no DB record.
- `POST /api/tenants/{tenant_id}/payments/{payment_id}/request-review` → `PaymentResponse` — the payer asks the receiver to review.
- `POST /api/tenants/{tenant_id}/payments/{payment_id}/approve` → `PaymentResponse` — the receiver approves.
- `POST /api/tenants/{tenant_id}/payments/{payment_id}/reject` → `PaymentResponse` — the receiver rejects.
- `get_payment_service` — the service dependency.

### `webhooks.py` — router prefix `/api/webhooks`, tag `webhooks`

- `POST /api/webhooks/{provider}/{user_id}` — receive a webhook from a payment provider. The `user_id` names the account whose webhook secret the payload is validated against.
  - The body is read as JSON, `application/x-www-form-urlencoded` or `multipart/form-data` (SePay lets the merchant choose the content type); all three collapse to the same dict.
  - The response is **exactly** `{"success": true}` — SePay counts a delivery as delivered on 200/201 with that body and retries everything else. This router is therefore excluded from the REST envelope (`courtpay.shared.envelope.EXCLUDED_PREFIXES`); wrapping it silently turned every real transaction into a failed delivery.
- `PARSERS = {"sepay": SePayParser()}` — the provider → parser registry.

### `bankqr.py`

- `build_bank_qr_payload(...)` — build the VietQR EMV string for a bank-transfer QR. Returns an EMV string (not a URL); the frontend renders the QR image locally.
- `parse_transfer_content(text)` / `extract_transfer_content(text)` — read and match a `BM`-prefixed transfer id (`TRANSFER_CONTENT_PREFIX = "BM"`, `TRANSFER_CONTENT_PATTERN`).
- `parse_settlement_content(text)` / `extract_settlement_content(text)` — read and match an `STL`-prefixed settlement batch id (`SETTLEMENT_CONTENT_PREFIX = "STL"`).
- `_crc16`, `_tlv_len` — the EMV encoding helpers.

### `bank_list.py`

- `BANK_LIST` — the Vietnamese banks the QR payloads can be addressed to: `id`, `name`, `code`, `bin`, `shortName`.

### `sepay.py`

- `SePayParser` — parser for SePay webhooks. `parse(payload)` and `validate(payload)`. Reads `id`, `transferAmount`, `content`, `description` and the provider-extracted `code`; `validate` matches the `Authorization: Apikey <user.webhook_secret>` header.

### `protocols.py`

- `PaymentParser` — `Protocol` for payment-provider webhook parsers (`parse`, `validate`).

### `payment_webhooks.py`

- `PaymentWebhooksMixin`
  - `process_webhook(user_id, provider, payload, auth_header=None)` — match an incoming bank webhook to the transfer or settlement it settles, and apply it. It is a mixin method on `PaymentService` and uses the service's own session.
    - **Idempotent by construction.** Deliveries are retried, replayed by an admin, and two webhooks may point at one endpoint. Every delivery is inserted under a savepoint and guarded by the unique index `uq_payment_webhooks_user_provider_txn` on `(user_id, provider, provider_transaction_id)`; the loser of a concurrent race backs out and returns the winner's row. The key is scoped to the merchant account — SePay ids are unique per account, so two merchants both legitimately receive transaction `92704`.
    - `transferType: "out"` is recorded with `status="ignored"` and acknowledged with `{"success": true}`; raising instead made the provider retry a money-out event forever.
  - `_insert_webhook_if_new(**fields)` — the insert-once helper returning `(webhook, created)`.
  - `_find_webhook_by_transaction_id(user_id, provider, transaction_id)` — the merchant-scoped dedupe lookup.
- `_parse_transfer_content_id` — extract the transfer id encoded in the webhook's content or description.
- `_parse_settlement_content_id` — extract the settlement batch id encoded in the webhook's content or description.

### `manual.py`

- `PaymentManualMixin`
  - `record_manual(...)` — record a payment made outside the webhook flow: the cash is spread across the pending transfers, or left as a credit.

### `reviews.py`

- `PaymentReviewsMixin`
  - `request_review(...)`, `approve_payment(...)`, `reject_payment(...)`, `verify(...)`, `reject(...)`
- `_authorize_receiver_or_admin`, `_authorize_payer_or_admin`, `_authorize_approver` — the role checks.
- `_load_transfer_or_raise`, `_load_tenant_member_or_raise` — the tenant-scoped lookups.
- `_build_review_request_actions` — the approve / reject buttons carried by the review-request notification.

### `qr.py`

- `PaymentQrMixin`
  - `generate_bank_qr(...)` — build the QR the payer shares, and the tenant it belongs to.
- `_validate_transfer_for_qr`, `_authorize_qr_topup`, `_authorize_qr_member_transfer`, `_authorize_qr_for_transfer`, `_resolve_qr_permissions` — the authorization chain.
- `_resolve_receiver_user`, `_resolve_bank_config`, `_apply_personal_bank_fallback` — who is paid, and which account receives the money.

## Invariants

- **The webhook secret is per user.** A webhook is validated against the
  `webhook_secret` of the user named in the path (`{provider}/{user_id}`),
  so one account's secret cannot settle another's transfer.
- **The QR is stateless.** `bank-transfer-requests` creates no DB record —
  it only encodes the transfer that already exists.
- **The QR content carries the target id.** The `BM`/`STL` prefix plus a
  32-hex id is how an inbound webhook is matched back to its transfer or
  settlement batch; the CRC-16 checksum validates the EMV string.
- **The payer and the receiver are derived from the transfer direction.** A
  topup (`from_member_id IS NULL`) is paid to the tenant's bank config; a
  member-to-member transfer falls back to the receiver's personal bank
  fields.
- **A bank-config lookup falls back to the tenant default** when no
  `bank_config_id` is supplied.
- **Review approval is restricted.** The payer may request a review; only
  the receiver or a tenant admin may approve or reject it.
- **A manual payment is spread FIFO across the pending transfers**, and any
  surplus is left as a credit on the member's balance.

## Side Effects

- Database writes on `payment_webhooks`, `transfers` (status, `paid_amount`,
  `verified_by`) and the affected members' balances.
- **Outbound network calls are not made here** — the VietQR payload is
  produced locally; the frontend renders the image. The only inbound call is
  the webhook POST.
- Enqueues notifications through the outbox (`../notifications/EGM.md`) when
  a payment is recorded or a review is requested.
- Writes an `activity_logs` row for the payment action.

## Verification

- Run: `cd backend && uv run pytest`
