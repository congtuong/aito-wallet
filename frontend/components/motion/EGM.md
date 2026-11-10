# Motion

## Overview
The shared motion primitives. They provide the page and tab transitions, the
slide-over, the staggered reveal, and the animated number ticker used across
the application, plus the single gate that honours the reader's reduced-motion
preference.

## Interface
- `PageTransition` — the route-level enter/exit transition.
- `TabTransition` — the transition between tabs of the same page.
- `SlideOver` — the sliding panel transition.
- `StaggerReveal` — the staggered reveal of a list of children.
- `NumberTicker` — the animated numeric counter.
- `whenMotionAllowed(setup)` — runs a GSAP setup only when reduced motion is
  not requested; returns the revert function.
- `usePrefersReducedMotion()` — the reactive reduced-motion flag (see
  [Hooks](./hooks/EGM.md)).
- `index.ts` — the barrel re-exporting `PageTransition`, `TabTransition`,
  `SlideOver`, `StaggerReveal`, and `NumberTicker`.

Subdirectory: [Hooks](./hooks/EGM.md) — the `usePrefersReducedMotion` hook.

## Invariants
- **Every** animated surface in the application opts out explicitly under
  reduced motion. The CSS media query in `globals.css` neutralises CSS
  animations, but a GSAP tween writes straight to the element's style, so the
  query never sees it — `whenMotionAllowed` is the one place that knows how.
- `whenMotionAllowed` creates a GSAP context, so the returned function reverts
  the context and is always the effect's own cleanup.
- The SSR snapshot of the reduced-motion flag is `false`, so the first paint
  matches the server.
- The animations must stay on compositor-friendly properties (`transform`,
  `opacity`); tweening `width`, `height`, or `padding` forces a layout reflow
  on every frame.
- The motion primitives are the sanctioned way to build a shared transition,
  but GSAP itself is not banned: a feature may import `gsap` directly as long as
  the tween runs through `whenMotionAllowed` (or behind an explicit
  `usePrefersReducedMotion` check) and its context is reverted on unmount. No
  animation may run without the reduced-motion gate.

## Side Effects
- Runs GSAP timelines on mount and reverts them on unmount.
- Reads the `prefers-reduced-motion` media query and subscribes to its changes.
- No network calls, no storage writes.

## Verification
- Run: `cd frontend && bun test`
