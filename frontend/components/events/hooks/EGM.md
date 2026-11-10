# Events Hooks

## Overview
Hooks owned by the events feature. Currently a single helper that keeps a
component mounted for a short grace period after its visibility flag flips to
false, so a panel's exit animation can play before the parent unmounts it.

## Interface
- `useDelayedUnmount(show: boolean, delayMs = 260): boolean` — returns `true`
  while the component should stay mounted.

## Invariants
- The hook returns `true` immediately when `show` is `true`.
- When `show` flips to `false`, the hook keeps returning `true` for `delayMs`
  milliseconds and only then returns `false`.
- `mounted` is synced through an effect, never through a `setState` during
  render — React 19 can drop render-phase updates in concurrent paths, which
  would leave the panel unmounted while it is still meant to be visible.
- The pending timer is cleared when `show` flips back or the component
  unmounts, so a re-open never leaves a stale timer behind.
- The default `delayMs` (260) deliberately exceeds the `SidePanel` unmount grace
  of 220 ms, so the panel is still mounted when the exit tween has finished.
  Callers that use a different transition must pass an explicit value.

## Side Effects
- Schedules a `window.setTimeout` while closing and clears it on cleanup.
- No network calls, no storage writes.

## Verification
- Run: `cd frontend && bun test`
