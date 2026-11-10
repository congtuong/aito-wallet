# Card

## Overview
The card surface primitive used by the expense (`cash-out`) feature. A shadcn-style
composition built on `class-variance-authority` (`cva`) that provides a bordered
container plus the header / title / description / content / footer slots that
expense detail and form surfaces compose into. It is the only card primitive in
the tree — the members feature ships no card of its own — so the dashboard,
finance, copilot and members surfaces import it from here.

## Interface
- `CardProps` — props contract for the `Card` root element.
- `Card` — root container; renders a `div` with the `card` base classes.
- `CardHeader` — header row wrapper.
- `CardTitle` — heading slot.
- `CardDescription` — supporting-text slot.
- `CardContent` — main body slot.
- `CardFooter` — footer row wrapper.
- `cardVariants` — `cva` variant map consumed by `Card` and by callers that need
  the raw class string.

## Invariants
- `Card` is a plain `div`; it renders no interactive behaviour of its own.
- Layout and spacing are expressed only through Tailwind utility classes
  composed via `cn`, so a caller-supplied `className` always wins over the
  defaults (Tailwind merge semantics).
- Every child slot (`CardHeader`, `CardTitle`, `CardDescription`, `CardContent`,
  `CardFooter`) is presentational and renders exactly the nodes it is given —
  no cloning, no injected props, no context.
- `cardVariants` is the single source of truth for the card surface styles;
  components must not re-declare the border/radius/shadow utilities inline.

## Side Effects
- None. The module is a pure presentational primitive with no state, no effects,
  no data access, and no browser API usage.

## Verification
- Run: `cd frontend && bun test`
