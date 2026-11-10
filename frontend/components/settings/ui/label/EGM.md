# Label

## Overview
Form label primitive for the settings feature. A forwarded-ref wrapper over the
native `<label>` element with the shared typography and disabled-state styling.

## Interface
- `Label` — the styled `<label>` element.
- `index.ts` — re-exports the module (`export * from './label'`).

## Invariants
- The component renders a native `<label>` so clicking the label focuses and
  activates the associated control.
- The `htmlFor` attribute must point at the id of the control it labels; the
  primitive cannot infer it.
- The disabled treatment is applied from the base classes when the label
  inherits a disabled state from the associated control's context.
- `className` is merged through `cn`.

## Side Effects
- None. No state, no effects, no data access.

## Verification
- Run: `cd frontend && bun test`
