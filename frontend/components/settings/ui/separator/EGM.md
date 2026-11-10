# Separator

## Overview
Horizontal / vertical rule primitive for the settings feature, used to divide
sections inside the collapsible settings cards and the forms they contain.

## Interface
- `Separator` — the styled separator element (forwarded ref).
- `index.ts` — re-exports the module (`export * from './separator'`).

## Invariants
- The separator is decorative by default (`decorative = true`), so Radix renders
  it with `role="none"` and `aria-hidden` and assistive technology does not
  announce it. Pass `decorative={false}` when the rule is meaningful content
  and should be exposed.
- Orientation is chosen through the `orientation` prop; the horizontal and
  vertical layouts must not be swapped by ad-hoc classes.
- `className` is merged through `cn`, so a caller may adjust spacing but not the
  rule's colour treatment.

## Side Effects
- None. No state, no effects, no data access.

## Verification
- Run: `cd frontend && bun test`
