# courtpay/services/settlements

> Domain rules: `docs/domain/money.md`. This file owns this package's symbols
> and local traps only.

## Overview

Settlement batches: a group of pending debts between one debtor and one
creditor that is settled as a unit. The service is assembled from mixins —
batch lifecycle, FIFO payment application, netting of pairwise debts, the
bank details behind a settlement, and the read queries — over a shared
`SettlementService`.

## Interface

### `service.py`

- `SettlementService(SettlementBatchesMixin, SettlementFifoMixin, SettlementNetMixin, SettlementBankMixin, SettlementQueriesMixin)`

### `batches.py`

- `SettlementBatchesMixin`
  - `get_or_create_batch(...)` — idempotent batch creation for a member pair. `notify=False` skips the creditor's "settlement created" request for mechanical callers (a webhook that is about to pay the batch).
  - `cancel_batch(...)` — cancel a pending batch.
  - `complete_batch(...)` — complete a batch.
- `_settlement_confirmed_message` — build the settlement-confirmed notification message.
- `_assert_actor_in_tenant` — ensure the actor exists in the tenant and is not archived.
- `_is_batch_cancellable_by` — whether the actor is the debtor of the batch or an admin/owner.
- `_open_transfers` — filter the transfers that are still pending/progressing/partially paid. A copy of this helper also lives in `fifo.py`.

### `fifo.py`

- `SettlementFifoMixin`
  - `apply_payment(...)` — apply a payment to a settlement in FIFO order; an overpayment leaves a credit behind.
- `_payer_message` / `_payee_message` — the two sides' copy for a payment event.
- `_open_transfers` — the same pending/progressing/partially-paid filter as in `batches.py`.

`apply_payment` enqueues one notification per side for **every** applied
payment, partial installments included: `settlement_confirmed` to the debtor
(`from_member_id`, what closed and what is left) and `settlement_received` to
the creditor (`to_member_id`, money arrived, from whom). `origin` (`webhook`,
`cash`, `app`) only changes the copy — the creditor's message names a bank
transfer so an automatic settlement is visibly a webhook, not a phantom
ledger move.

### `net_settlement.py`

- `SettlementNetMixin`
  - `create_net_settlement(...)` — applies the smaller side FIFO against the
    larger side; the larger side keeps its original rows (one may become
    `partially_paid`) and its remaining rows become the net batch.
  - `auto_net_pair(...)` — called when a transfer creation makes both
    directions outstanding; no synthetic transfer is created.
  - `bulk_create_net_settlements(...)`

### `bank.py`

- `SettlementBankMixin`
  - `generate_qr(...)` — builds the VietQR from the shared bank resolution and the batch's remaining amount.
- `bank_resolution.resolve_settlement_bank_details(...)` — the single fallback chain: explicit `bank_config_id` → tenant default → creditor's `User` bank fields → any tenant config (ordered deterministically). Close notifications use the same resolver, so a creditor with personal bank fields is configured without a tenant default.

### `payment_requests.py`

- `SettlementPaymentRequestsMixin`
  - `resolve_debtor_email(member_id)` — `(address, reason)`. The reason is one
    of `no_account` (ghost), `no_email`, `opted_out`, `email_disabled`; it is
    the same policy the outbox applies, so a surface can explain the missing
    address instead of offering a button the backend refuses.
  - `request_payment(tenant_id=..., batch_id=..., actor_member_id=...)` —
    queue exactly one `settlement_payment_requested` email (QR attached, the
    batch's remaining amount, its transfer count) to the batch's debtor.
- Refusals are typed: `PaymentRequestNotFound`, `PaymentRequestForbidden`,
  `PaymentRequestInvalid(code, message)`, `EmailNotDeliverable(reason)`,
  `EmailNotConfigured`, `NoBankDetails`, `PaymentRequestTooSoon`. All checks
  run before `enqueue`, so a refusal writes nothing.
- `PAYMENT_REQUEST_COOLDOWN` — five minutes per `(tenant, batch)`, read from
  the last notification row's `created_at`, so it holds across workers.
- `PAYMENT_REQUEST_TYPE` — the notification type; its route mapping lives in
  `../notifications/actions/specs.py`.

Rules: only the creditor of the batch or staff may ask; the batch must be
`pending` with a debtor and a positive remaining amount; the debt must have a
QR source (`generate_qr`) and email must be configured. Ghosts stay in-app —
their in-app copy still lands, the mail leg is skipped by the channel policy.

### `queries.py`

- `SettlementQueriesMixin`
  - `get_credit_pairs(...)`, `get_debt_pairs(...)`
  - `list_batches(...)`, `get_batch_for_tenant(...)`, `get_batch_with_members(...)`, `list_batches_with_member_names(...)`
- `_transfer_to_payload` — serialize a transfer for the debt-pairs response.
- `_build_pair_summary` — build the aggregated summary for one counterparty.

### Confirmations

- `confirm_receipt(actor, *, transfer_id=None, batch_id=None, amount=None)` —
  the single authorised entry point for "money arrived". Exactly one scope:
  a transfer (only that transfer; then the pair's pending batch is reconciled)
  or a batch (oldest-first FIFO). Authorisation and the top-up rule live in
  `services/transfers/authorization.py`; an amount above what is outstanding is
  refused, never clamped.
- Ordering: every writer takes the pair advisory lock, then the batch row,
  then the transfer rows (`shared/locks.py`).

### `port.py`

- `new_settlement_service(...)` — the settlement service, resolved on demand.
- `get_or_create_batch(...)` — the settlement batch of one member pair.
- `apply_payment(...)` — apply a payment to a settlement batch.

## Invariants

- **A batch pairs exactly one debtor with one creditor.** The pair is
  derived from the transfers, not supplied by the caller.
- **Batch creation is idempotent.** Asking twice for the same pair returns
  the same batch rather than creating a duplicate.
- **A payment is applied FIFO.** The oldest outstanding transfers are paid
  first, and any surplus becomes a credit on the member's balance.
- **Only the debtor or an admin/owner may cancel a batch.** Cancelling
  withdraws the settlement *request*; the underlying transfers keep their
  status — the money is still owed.
- **The actor must be an active member of the tenant.** An archived member
  is refused.
- **Every lookup is tenant-scoped.** A batch id from another tenant is not
  found.
- **The transfer service reads batches through the port**, not by importing
  the settlement service — see `../transfers/EGM.md`.

## Side Effects

- Database reads and writes on `settlement_batches`, `transfers`,
  `bank_configs` and member `balance` columns.
- Enqueues notifications through the outbox (`../notifications/EGM.md`):
  `complete_batch` sends the debtor's confirmed copy, and `apply_payment`
  sends one row to each side on every payment (partial included).
- The QR is produced locally as an EMV string — no outbound network call.
- `request_payment` enqueues one email row only; nothing is auto-sent when a
  batch is created.

## Verification

- Run: `cd backend && uv run pytest`
