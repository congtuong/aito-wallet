# OtpInput

## Overview

One-time-code / PIN entry rendered as a row of single-cell inputs. It is the shared primitive for every 6-digit code in the app — email verification codes, the guest (PIN) portal sign-in, and PIN resets.

The component is fully controlled: the caller owns the digits and passes them back through `onChange`. Nothing is stored in local component state, so the value can be validated, cleared, or reset by the parent at any time.

## Interface

- `OtpInput` — the component (`otp-input.tsx`).
- `OtpInputProps` — props interface (`otp-input.tsx`):
  - `value: string` — current value, digits only, at most `length` characters.
  - `onChange: (value: string) => void` — called with the new value whenever a digit changes.
  - `length?: number` — number of cells; defaults to `6`.
  - `onComplete?: (value: string) => void` — fired once all cells are filled.
  - `disabled?: boolean` — disables every cell (submit in flight, lockout).
  - `className?: string` — class for the wrapping flex container.
  - `cellClassName?: string` — class applied to each individual cell input.
  - `ariaLabel?: string` — group label; defaults to `"One-time code"`.
  - `"data-testid"?: string` — root test hook; each cell also gets `${testId}-${index}`.
- `export * from './otp-input'` — the package barrel (`index.ts`).

## Invariants

- The component is fully controlled — the digits live in the caller's `value`; the component never keeps a copy.
- Only digits are ever emitted: `setCell` strips every non-numeric character before distributing input, and the joined value is truncated to `length`.
- The emitted value is never longer than `length`; a multi-character paste beyond the last cell is dropped, not wrapped.
- `onComplete` fires only when the joined value reaches exactly `length` characters.
- Focus auto-advances to the next cell after a digit is entered, and never moves past the last cell.
- Backspace on an already-filled cell clears it; Backspace on an empty cell clears **and** focuses the previous cell, so one keystroke deletes one digit.
- ArrowLeft / ArrowRight move the caret between cells and prevent the native caret movement.
- Paste is intercepted only when the pasted text contains at least one digit; the digits are spread across the cells starting at the focused cell and focus moves to the last filled cell. A paste with no digits is left to the browser.
- The value is selected on focus so typing replaces the cell content instead of appending.
- Each cell is a separate `<input>` with `inputMode="numeric"`, `maxLength={1}`, `autoComplete="one-time-code"`, and an `aria-label` of `"<ariaLabel> digit N"`.
- The wrapper is exposed as `role="group"` with the `ariaLabel` as its accessible name.

## Side Effects

- Focus moves between cells via `element.focus()` and `element.setSelectionRange(0, 1)`.
- Paste handling calls `preventDefault()` on the paste event when the clipboard contains digits, so the browser's default single-cell paste does not run.
- Key handling calls `preventDefault()` for Backspace, ArrowLeft, and ArrowRight to override native caret behaviour.
- No network calls, no storage access, no timers.

## Verification

- Run: `cd frontend && bun test`
