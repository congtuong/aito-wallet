# Parts Helpers

## Overview
The shared class-name utility for the whole `components/parts` tree and every
primitive that composes with it.

## Interface
- `cn(...inputs: ClassValue[])` — merges conditional class values with
  `clsx` and resolves Tailwind conflicts with `tailwind-merge`.

## Invariants
- `cn` is the only sanctioned way to combine class names in this tree; a
  component must not use raw string concatenation for conditional classes,
  because that produces conflicting Tailwind utilities.
- `tailwind-merge` gives the *last* utility priority, so a caller-supplied
  `className` always overrides the primitive's defaults.
- The helper is pure and framework-agnostic — it accepts `clsx` `ClassValue`
  inputs (strings, arrays, conditional objects).

## Side Effects
- None. Pure function; no state, no I/O.

## Verification
- Run: `cd frontend && bun test`
