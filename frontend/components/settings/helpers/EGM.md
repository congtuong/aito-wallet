# Settings Helpers

## Overview
Pure helpers for the bank-transfer settings surface. They decide whether a bank
account is usable, normalise a typed amount, and mask an account number for
display.

## Interface
- `isBankAccountConfigured(account)` — reports whether a stored bank account has
  all three required fields (`bank_bin`, `bank_account_number`,
  `bank_account_name`).
- `normalizePositiveAmount(value: string | number)` — parses a typed amount
  into a positive safe integer, or returns `null` when the input is not a
  usable amount.
- `maskBankAccountNumber(value)` — masks an account number for display.

## Invariants
- A bank account is only "configured" when **all three** fields are present;
  a partially filled account is treated as not configured, and the transfer
  flow must block on it.
- `normalizePositiveAmount` returns `null` for anything that is not a positive
  safe integer — zero, negative, fractional, `NaN`, and unparseable strings all
  yield `null` rather than a coerced number. The caller must handle `null`
  instead of assuming a number.
- A numeric input is accepted as-is when it is already a positive safe
  integer; a string input is trimmed before parsing.
- `maskBankAccountNumber` returns `'Not configured'` for a missing value and
  keeps the last four digits of a configured one; an account of four
  characters or fewer is returned unmasked.
- All helpers are pure.

## Side Effects
- None. Pure functions over plain values.

## Verification
- Run: `cd frontend && bun test`
