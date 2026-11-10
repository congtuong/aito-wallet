# Copilot Helpers

## Overview
Small environment helper for the copilot feature. It gates developer-only UI
(the chat debug panel) behind the build mode so the check is expressed in one
place instead of being repeated as inline `process.env.NODE_ENV` comparisons.

## Interface
- `isDevEnv()` — returns `true` when `process.env.NODE_ENV === 'development'`.

## Invariants
- `isDevEnv` is the only sanctioned way to decide whether to render debug UI in
  this feature; callers must not inline the environment comparison.
- The helper is pure with respect to the environment: it reads
  `process.env.NODE_ENV` at call time and never mutates it.

## Side Effects
- None. No I/O, no state.

## Verification
- Run: `cd frontend && bun test`
