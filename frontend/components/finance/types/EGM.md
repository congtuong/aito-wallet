# Finance Types

## Overview
Domain type module for the finance feature's recurring-expense surface. It
declares the recurring cash-out request/response shapes.

## Interface
- `RecurringCashOutLineItemCreate` — a line item inside a recurring expense.
- `RecurringCashOutLineItemResponse` — the server-side line item of a recurring
  expense.
- `RecurringCashOutCreate` — the create-recurring-expense request body.
- `RecurringCashOutUpdate` — the update-recurring-expense request body.
- `RecurringCashOutResponse` — a recurring expense as returned by the API.
- `index.ts` — re-exports the module's types.

## Invariants
- The recurring line-item shape mirrors the one-off cash-out line item
  (`CashOutLineItemCreate`); the two must stay compatible so a recurring
  expense can be converted into a single expense without reshaping.
- Amounts are integer VND.
- The recurring rule carries the same split contract as a normal expense:
  `custom_amounts` only for a `custom` split, `percentages` only for a
  `percentage` split.
- The module is type-only — no runtime values.

## Side Effects
- None. Pure type declarations.

## Verification
- Run: `cd frontend && bun test`
