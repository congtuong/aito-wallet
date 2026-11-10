# Badge

## Overview
Compact status chip primitive used across the members feature. A `cva`-driven
wrapper over a `div` with semantic status variants (`success`, `warning`,
`info`) in addition to the standard `default` / `secondary` / `destructive` /
`outline` set.

## Interface
- `BadgeProps` — extends the native `div` attribute set plus
  `VariantProps<typeof badgeVariants>`.
- `Badge` — the styled chip element.
- `badgeVariants` — `cva` variant map; the source of truth for badge surfaces.
- `index.ts` — re-exports the module (`export * from './badge'`).

## Invariants
- The badge is a non-interactive `div`; it never renders a button or a link.
- The visual variant is chosen exclusively through `badgeVariants` — callers
  pass `variant`, never hand-written colour utilities for the surface (they may
  still add layout utilities through `className`).
- `className` is merged through `cn`, so caller utilities override the defaults.
- Status variants are tuned for both light and dark themes; the alpha-based
  classes must not be replaced with fixed hex values.

## Side Effects
- None. Pure presentational primitive; no state, no effects, no data access.

## Verification
- Run: `cd frontend && bun test`
