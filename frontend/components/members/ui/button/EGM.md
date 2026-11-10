# Button

## Overview
Button primitive used by the members feature and imported by several sibling
features. It wraps `@base-ui/react/button` (not the native `<button>`) and adds
a `cva` variant map covering tone (`default`, `outline`, `secondary`, `ghost`,
`destructive`, `link`, `primary-glow`, `accent`, `soft`) and size (`default`,
`xs`, `sm`, `lg`, `icon`, `icon-xs`, `icon-sm`, `icon-lg`).

## Interface
- `buttonVariants` — `cva` variant map; the source of truth for button surfaces.
- `Button` — the styled button element; accepts
  `ButtonPrimitive.Props & VariantProps<typeof buttonVariants>`.
- `index.ts` — re-exports the module (`export * from './button'`).

## Invariants
- The component always renders a real `<button>` element so keyboard activation,
  disabled semantics, and form participation work without extra wiring.
- `variant` defaults to `default` and `size` defaults to `default`; callers
  override only what they need.
- `disabled` and `aria-invalid` styling is provided by the base classes —
  callers must not re-implement the disabled treatment inline.
- `className` is merged through `cn`, so caller utilities win over the variant
  classes.
- Icons inside the button are sized by the base classes; callers should not add
  a conflicting `size-*` utility unless the layout demands it.

## Side Effects
- None by itself. The Base UI primitive adds no network, storage, or global
  listener side effects.

## Verification
- Run: `cd frontend && bun test`
