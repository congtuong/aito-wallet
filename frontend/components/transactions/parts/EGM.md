# Transactions Parts

## Overview
The sub-component layer of the transactions feature. It contains the bank-QR
panel and its pieces, the bank-transfer form panel, the settlement QR states
and actions, the transaction form fields, and the transaction history rows and
filters.

## Interface
Bank QR panel:
- `BankQrPanel` — the composed bank-QR panel.
- `BankQrImage` / `BankQrImageProps` — the QR canvas.
- `BankQrAccountDetails` / `BankQrAccountDetailsProps` — the receiving account
  block.
- `BankQrDetailsList` / `BankQrDetailsListProps` — the detail rows.
- `BankQrActionButtons` / `BankQrActionButtonsProps` — the action row.
- `BankQrEmptyState` — the "nothing to show" state.

Bank transfer form:
- `BankTransferFormPanel` / `BankTransferFormPanelProps` — the transfer form.
- `PendingTransferSelect` / `PendingTransferSelectProps` — the pending-transfer
  picker.
- `ReceivingAccountSelect` / `ReceivingAccountSelectProps` — the receiving
  account picker.
- `TransferSummaryPanel` / `TransferSummaryPanelProps` — the amount summary.
- `parseAmountInput` — parses a typed amount into a number.

Settlement QR:
- `SettlementOverpaymentWarning` / `SettlementOverpaymentWarningProps` — the
  overpayment warning.
- `SettlementQrConfirmActions` / `SettlementQrConfirmActionsProps` — the
  confirm row.
- `SettlementQrActionFooter` / `SettlementQrActionFooterProps` — the footer.
- `SettlementQrFooterNote` / `SettlementQrFooterNoteProps` — the footnote.
- `SettlementQrLoadingState`, `SettlementQrPaidState`,
  `SettlementQrBankMissingState`, `SettlementQrStateShell` — the QR states.

Transaction form and history:
- `TransactionFormAmountFields` / `TransactionFormMemberFields` — the form
  fields.
- `TransactionFormSubmitButton` / `TransactionFormSubmitButtonProps` — the
  submit button.
- `TransactionHistoryFilters` / `TransactionHistoryFiltersProps` — the filter row.
- `TransactionHistoryRows` / `TransactionHistoryRowsProps` /
  `TransactionRowActions` — the history rows.
- `UnifiedTransaction` — the merged row shape used by the history table.
- `TypeFilter` / `StatusFilter` — the type and status filters of the history table.
- `mergeTransactions` — merges payments and transfers into one ordered list.
- `filterTransactions(transactions, typeFilter, statusFilter, memberFilter)` — applies the type, status and member filters together.
- `getMemberName` / `getStatusVariant` — row helpers, owned by `transaction-history-helpers.ts` and re-exported by `bank-transfer-helpers.ts`.
- `Translate` — the translator function type.

## Invariants
- `mergeTransactions` produces one `UnifiedTransaction` per payment/transfer
  and orders the result newest-first; the history table renders only this
  merged shape.
- `filterTransactions` applies the type filter and the status filter together;
  an unselected filter must not exclude rows.
- `getStatusVariant` maps a raw status onto the badge variants used across the
  app — the mapping lives with the shared status helper
  (`statusVariant`), not inline here, and the second copy that used to sit in
  `bank-transfer-helpers.ts` is now a re-export of this one.
- The QR states are mutually exclusive: loading, paid, and bank-missing are
  distinct renderings of the same slot, and exactly one applies at a time.
- The bank-missing state is shown when the failure is classified as a missing
  bank configuration (see `isMissingBankConfigError`), and it prompts the user
  to configure a bank account rather than showing a generic error.
- The overpayment warning is rendered when the paid amount exceeds the
  outstanding amount; it never silently accepts the difference.
- The parts are presentational and fully controlled; they do not fetch data.

## Side Effects
- None directly. The parts receive already-loaded data and callbacks; the API
  calls live in the parent components (`../EGM.md`).

## Verification
- Run: `cd frontend && bun test`
