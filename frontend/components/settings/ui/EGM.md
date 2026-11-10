# Settings UI

## Overview
The settings feature's local design-system surface. It holds the PIN input
composed on top of the shared `Input` primitive, plus the `input`, `label`, and
`separator` primitives this feature ships for itself.

## Interface
- `PinInputProps` — extends the `Input` props with `value`, `onValueChange`,
  and optional `length` (defaults to `6`, the global PIN length); the native
  `type` / `inputMode` / `pattern` / `maxLength` / `value` / `onChange`
  attributes are omitted from the inherited props.
- `PinInput` — the digit-only PIN field.
- Subdirectories:
  - [Input](./input/EGM.md) — the single-line text input primitive.
  - [Label](./label/EGM.md) — the form label primitive.
  - [Separator](./separator/EGM.md) — the horizontal/vertical rule primitive.

## Invariants
- `PinInput` renders as `type="password"` with `inputMode="numeric"` and
  `pattern="[0-9]*"`, so the value is masked and the mobile keyboard is
  numeric.
- Non-digit characters are stripped on change and the value is truncated to
  `length`; a PIN can never contain anything but digits.
- `length` defaults to `6` — the global PIN length — and changing it changes
  both the accepted value length and the input's `maxLength`.
- The consumer controls the value: `PinInput` holds no internal state and
  reports through `onValueChange`.
- The primitives below are the only form primitives this feature uses; a
  parallel input/label implementation inside `settings/` would break the
  shared focus and invalid-state styling.

## Side Effects
- None. No state beyond the controlled value, no effects, no network calls.

## Verification
- Run: `cd frontend && bun test`
