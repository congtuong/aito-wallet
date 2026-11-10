# Bank Config Types

## Overview
Type module for the bank configuration feature. It declares the shape of a bank
option as it is presented to the user and re-exports it from the feature's type
barrel.

## Interface
- `BankOption` — a selectable bank entry: `id`, `name`, `code` (display-only bank
  code), `bin` (the bank identifier matched by the selector and persisted as
  `bank_bin`), and `shortName` (the short label shown in the selector and the
  masked bank summary).
- `index.ts` — re-exports the module's types.

## Invariants
- `BankOption` is the single representation of a bank choice across the
  bank-configs selector and the transaction bank-transfer flow; the two must
  not diverge into parallel shapes.
- The bank identifier carried by a `BankOption` is its `bin` field, and that
  value is what is persisted on the user bank account (`bank_bin`) and
  submitted with a transfer. `BankOption.code` is a display-only bank code and
  is never persisted or submitted.
- The module is type-only — it declares no runtime values and no logic.

## Side Effects
- None. Pure type declarations; no runtime code is emitted.

## Verification
- Run: `cd frontend && bun test`
