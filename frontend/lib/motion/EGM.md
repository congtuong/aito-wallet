# Motion (Animation Tokens & Helpers)

## Overview

The animation design system for the CourtPay frontend. It encodes the project motion rules as typed constants — durations, easings, stagger limits, and reusable GSAP preset recipes — so that no component invents its own timing. It also provides the GSAP lifecycle helper that keeps tweens scoped to a React element and honours the user's reduced-motion preference.

Everything here is token-and-helper level; no component-specific animation lives in this package.

## Interface

- `D` — duration tokens in seconds: `instant` (0), `fast` (0.1), `base` (0.3), `layout` (0.4), `entrance` (0.6) (`tokens.ts`).
- `EXIT_RATIO` — `0.75`; exit duration is 75% of the matching entrance duration (`tokens.ts`).
- `STAGGER` — `0.04` (40ms) delay between staggered items (`tokens.ts`).
- `STAGGER_MAX_TOTAL` — `0.5` (500ms) cap on the total stagger sequence (`tokens.ts`).
- `E` — easing tokens, all cubic-bezier strings: `quart` (default UI ease), `quint` (snappier), `expo` (reveals / entrances) (`easings.ts`).
- `PRESETS` — reusable GSAP recipes pinning duration + ease: `PRESS` (100ms quart), `MAGNETIC` (300ms quint), `GLOW_PULSE` (600ms expo, infinite yoyo) (`tokens.ts`).
- `useGsapContext<T extends HTMLElement>(setup, deps?)` — wraps `gsap.context` in an effect, returns a ref to bind to the animated element, and reverts the context on unmount (`gsap-context.ts`).

## Invariants

- Durations follow the 100/300/500 rule; `D.entrance` (0.6s) is the maximum permitted entrance duration. Exits are `entrance * EXIT_RATIO`.
- Stagger is 30–60ms per item and the total sequence must not exceed `STAGGER_MAX_TOTAL` (500ms).
- Easings are cubic-bezier strings, **not** GSAP ease names. `linear`, `bounce`, and `elastic` are banned; `Power2`/`Power3` are not used for UI movement.
- GSAP accepts the cubic-bezier strings directly: `gsap.to(el, { x: 0, duration: D.entrance, ease: E.expo })`.
- `PRESETS` values are meant to be spread into a tween so callers override only the deltas (`x`, `scale`, `opacity`), never `duration`/`ease` — the presets exist to keep timing consistent.
- `useGsapContext` is generic over the element type so callers keep the specific JSX ref type (`<form ref={...}>`, `<section ref={...}>`) instead of widening to `HTMLElement`.
- `useGsapContext` must call `ctx.revert()` on cleanup — a GSAP tween writes directly to the element's inline style, so without a revert the element stays mutated after unmount.
- `useGsapContext` short-circuits when the user prefers reduced motion: the CSS media query in `globals.css` cannot neutralise a GSAP tween, so the opt-out has to happen in JS, once, in this helper.
- `useGsapContext` re-creates the context when `deps` change or when the reduced-motion preference flips.

## Side Effects

- `useGsapContext` creates a `gsap.context` and, on cleanup, calls `ctx.revert()` — this mutates the inline styles of the bound element.
- `useGsapContext` subscribes to the OS reduced-motion preference via `usePrefersReducedMotion` and re-runs when it changes.
- The `GLOW_PULSE` preset is an infinite `repeat: -1, yoyo: true` tween; the caller is responsible for killing it (`ctx.revert()`), otherwise it keeps running after unmount.
- The token modules are pure: importing them has no side effect.

## Verification

- Run: `cd frontend && bun test`
