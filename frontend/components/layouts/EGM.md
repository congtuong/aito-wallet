# Layouts

## Overview
The shared page chrome for the public and onboarding surfaces.

## Interface
- `PublicSplitLayout` — the two-column layout used by the share landing, the
  share PIN page, and the Telegram-link page. Props: `eyebrow`, `heading`,
  optional `body`, optional `footer`, `children` (the right-hand content), and
  optional `contentClassName`.

## Invariants
- The layout is identical across the public pages, so the per-page files own
  only the content. The duplicated `grid lg:grid-cols-[…]` markup that lived in
  three places is consolidated here — a page must not re-declare the two
  column grid.
- The right-hand content is width-constrained (`max-w-md`) and vertically
  centred at the `lg` breakpoint; `contentClassName` exists so a caller can
  replace the default card chrome (the share landing wraps a single button, not
  a card) — it must not be used to change the layout's grid.
- `eyebrow` and `heading` are required; the aside is meaningless without them.
- The layout is a server component: it holds no state and no browser API.

## Side Effects
- None. Pure markup.

## Verification
- Run: `cd frontend && bun test`
