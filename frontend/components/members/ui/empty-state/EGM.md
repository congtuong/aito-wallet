# EmptyState

## Overview
Reusable "nothing here yet" block used by the members feature when a list has
no rows. It renders an optional icon, a title, optional body copy, and up to two
call-to-action links that navigate with the Next.js `Link` component.

## Interface
- `Props` — `title`, optional `body`, optional `primaryCta` / `secondaryCta`
  (each `{ label, href }`), optional `icon`.
- `EmptyState` — the rendered empty-state block.

## Invariants
- `title` is required; the block is meaningless without a headline.
- At least one CTA is expected to be present when the empty state represents a
  recoverable situation; both CTAs are optional so read-only surfaces can omit
  them.
- CTAs are real links (`next/link`), not buttons — they navigate rather than
  dispatch an action.
- The block must not hide its CTAs behind a JavaScript-only animation: the base
  styles keep the content visible without hydration (motion-craft §8 — no
  `opacity: 0` base).

## Side Effects
- Client-side navigation via `next/link` when a CTA is clicked.
- No state, no effects, no network calls, no storage writes.

## Verification
- Run: `cd frontend && bun test`
