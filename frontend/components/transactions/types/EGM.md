# Transactions Types

## Overview
Domain type module for the transactions feature. It declares the payment,
transfer, and bank-configuration shapes exchanged with the API.

## Interface
- `PaymentCreate` — the create-payment request body.
- `PaymentResponse` — a payment record.
- `BankTransferQRRequest` — the body used to request a bank-transfer QR.
- `BankTransferQRResponse` — the bank-transfer QR payload (amount, counterparties,
  bank details, and the QR payload to encode).
- `TransferCreate` — the create-transfer request body.
- `TransferResponse` — a transfer record (from/to member, amount, status,
  settlement method).
- `BankConfigResponse` — the resolved bank configuration for a transfer.
- `index.ts` — re-exports the module's types.

## Invariants
- Amounts are integer VND.
- `TransferResponse.status` mirrors the backend's open status string. The
  finance status helper knows `pending`, `progressing`, `completed`,
  `rejected` and `cancelled`; any other value falls back to a neutral tone
  rather than being rejected.
- `TransferResponse.settlement_method` distinguishes a bank transfer from an
  in-app settlement; the members helper filters pending bank settlements on
  exactly that field.
- `BankTransferQRRequest`/`Response` mirror the copilot QR tool payload: the
  same QR payload builder serves both the manual transfer flow and the copilot
  renderer.
- The module is type-only — no runtime values.

## Side Effects
- None. Pure type declarations.

## Verification
- Run: `cd frontend && bun test`
