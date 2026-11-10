# Bank Configs

## Overview
The bank-picker surface used when a user configures the bank account that
receives transfers. It is a searchable combobox over the list of supported
Vietnamese banks.

## Interface
- `BankSelector` — props: `value` (the bank BIN), `bankList: BankOption[]`,
  `onChange(bank: BankOption)`, optional `label`, optional `placeholder`,
  optional `required`, optional `className`, optional `id` (defaults to
  `bank-selector`).
- `BankSelectorProps` — the props contract.
- Subdirectory: [Types](./types/EGM.md) — the `BankOption` shape.

## Invariants
- `value` is the bank **BIN**, not the display name; the selected bank is
  resolved by looking the BIN up in `bankList`.
- The list is filtered case-insensitively across the bank's short name, its
  full name, and its BIN, so a user can search by any of the three.
- The dropdown closes when a click lands outside it; the outside-click listener
  is registered on `document` and removed on unmount.
- The label is associated with the control through the `id` prop, so the
  combobox has an accessible name.
- The component is fully controlled: it never changes the selected bank on its
  own, it only reports the chosen `BankOption` through `onChange`.

## Side Effects
- Registers and removes a `document` `mousedown` listener for the
  outside-click detection.
- No network calls; the bank list is supplied by the parent. No storage
  writes.

## Verification
- Run: `cd frontend && bun test`
