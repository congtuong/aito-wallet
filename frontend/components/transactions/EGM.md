# Transactions

## Overview
The transactions feature. It covers the transaction history table, the create
transaction form, the bank-transfer QR card, the settlement QR modal, and the
simple transfer QR modal.

## Interface
- `TransactionHistoryTable` — the ledger table; props `TransactionHistoryTableProps`.
  It is the module's default export (`import TransactionHistoryTable from "..."`).
- `TransactionHistoryTableProps` — the props contract.
- `TransactionForm` — the create-transaction form; props `TransactionFormProps`.
- `TransactionFormProps` — the props contract.
- `BankTransferQrCard` — the bank-transfer QR card; props
  `BankTransferQrCardProps`.
- `SettlementQrModal` — the settlement QR dialog; props `SettlementQrModalProps`.
- `SimpleTransferQrModal` — the simple transfer QR dialog; props
  `SimpleTransferQrModalProps`.
- Subdirectories:
  - [Helpers](./helpers/EGM.md) — the missing-bank-config classifier.
  - [Parts](./parts/EGM.md) — the QR panels, form fields, and history rows.
  - [Types](./types/EGM.md) — the payment, transfer, and bank-config shapes.
  - [UI](./ui/EGM.md) — the QR modal and select primitives.

## Invariants
- The history table renders the **merged** list of payments and transfers
  (`UnifiedTransaction`), ordered newest-first, so a payment and a transfer
  never appear as two unrelated tables.
- The type filter, the status filter and the member filter are applied
  together, and an unselected filter must not exclude rows.
  `filterTransactions(transactions, typeFilter, statusFilter, memberFilter)`
  takes all three.
- A transfer amount is an integer VND value; the table renders it through the
  shared formatter.
- A missing bank configuration is detected with `isMissingBankConfigError` and
  surfaced as a "configure your bank account" prompt, not as a generic error.
- The QR modals reuse the shared `QrModal` primitive, so the QR payload, the
  amount formatting, and the high-contrast colour handling are identical in
  the settlement, the simple transfer, and the copilot flow.
- The paid amount sent when confirming a settlement is the amount the user
  entered — it is never recomputed client-side.
- The forms disable their submit while a request is in flight.

## Side Effects
- Issues the transaction API calls: the paged history, the payment creation,
  the transfer creation, and the settlement confirmation.
- Generates the QR image client-side through the `qrcode` library (inside the
  shared `QrModal` primitive).
- Copies the payment payload / account details to the clipboard on request.
- Surfaces failures through the `sonner` toast.

## Verification
- Run: `cd frontend && bun test`
