# Forms Helpers

## Overview
The numeric-input helpers shared by every amount and quantity field. They exist
because HTML5 `type="number"` still lets some keyboards — and paste — deliver
letters, which then reach the form state and the payload builder.

## Interface
- `digitsOnly(raw: string): string` — strips everything except ASCII digits;
  preserves the empty string.
- `numericInputChange(setter)` — an `onChange` handler for an integer-only
  input whose state is a string; stores the sanitised string.
- `numericInputChangeToNumber(setter, fallback = 0)` — an `onChange` handler
  for an integer-only input whose state is a number; writes
  `Number.isFinite(parsed) ? parsed : fallback`.

## Invariants
- `digitsOnly` removes every non-ASCII-digit character, so the result is always
  parseable as an integer; the empty string stays the empty string (it must not
  become `"0"`).
- `numericInputChange` keeps the raw *string* in state, so a partially typed
  amount (`""`, `"1"`, `"12"`) is representable and the submit code can
  `parseInt` / `Number` it directly.
- `numericInputChangeToNumber` writes `Number.isFinite(parsed) ? parsed :
  fallback`, so the field never shows a leading-zero quirk of a controlled
  string and never stores `NaN`.
- The helpers are pure and are the only sanctioned way to sanitise a numeric
  field; a feature must not filter digits inline.

## Side Effects
- None. The handlers only call the setter they are given; they do not fetch,
  navigate, or persist anything.

## Verification
- Run: `cd frontend && bun test`
