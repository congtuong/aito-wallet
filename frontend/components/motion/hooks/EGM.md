# Motion Hooks

## Overview
The reduced-motion hook used by every animated surface in the application. It
exposes the reader's `prefers-reduced-motion` preference as reactive state.

## Interface
- `usePrefersReducedMotion(): boolean` — `true` when the reader asked for
  reduced motion.

## Invariants
- The hook is built on `useSyncExternalStore`, so the value is correct during
  hydration and updates live when the OS-level preference changes.
- The server snapshot is `false`: the server cannot know the preference, and
  rendering the animated variant on the server keeps the first paint stable.
- `window.matchMedia` is guarded for the server (`typeof window === "undefined"`)
  and for environments without `matchMedia`.
- The media query is exactly `(prefers-reduced-motion: reduce)`.
- The listener is removed on unmount — the `change` handler must not leak.

## Side Effects
- Subscribes to the `prefers-reduced-motion` media query while the component is
  mounted and unsubscribes on cleanup.
- No network calls, no storage writes.

## Verification
- Run: `cd frontend && bun test`
