# Input

## Overview
Single-line text input primitive for the settings feature (bank configuration,
webhook secret, tenant profile, AI settings). A forwarded-ref wrapper over the
native `<input>` element with the shared focus and invalid-state styling.

## Interface
- `InputProps` — `React.InputHTMLAttributes<HTMLInputElement>`.
- `Input` — the styled `<input>` element.
- `index.ts` — re-exports the module (`export * from './input'`).

## Invariants
- The component renders a real `<input>` so native behaviour (type coercion,
  autofill, keyboard) is preserved.
- It is a controlled primitive: `value` / `onChange` come from the parent; the
  component holds no internal state.
- The invalid state is expressed through `aria-invalid`, and the base classes
  style that state — callers must not add a bespoke red border.
- `className` is merged through `cn`, so caller utilities override the defaults.
- Numeric fields that must reject non-digits use the `forms` numeric-input
  helpers rather than ad-hoc filtering inside the primitive.

## Side Effects
- None. No state, no effects, no data access.

## Verification
- Run: `cd frontend && bun test`
