# Share Hooks

## Overview
The countdown hook behind the share portal's lockout timer.

## Interface
- `useCountdown(deadline: number | null, intervalMs = 1000)` — returns
  `{ seconds: number; expired: boolean }`.

## Invariants
- `seconds` is the floored number of seconds remaining; it is `0` once the
  deadline has passed.
- `expired` is true exactly when `seconds === 0`.
- A `null` deadline means "no timer" and yields `{ seconds: 0, expired: false }`
  — not expired, simply absent. The caller must distinguish that from a real
  expiry.
- The interval is not started when the deadline has already passed; the caller
  can then drop the component entirely.
- `now` is deliberately **not** a dependency of the interval effect: including
  it would tear down and re-create the interval on every tick. The interval
  reads `Date.now()` fresh each fire, so the remaining time stays accurate.
- The default interval is 1 second so the `MM:SS` text stays legible; a
  compact minute-only UI passes `1000` explicitly.

## Side Effects
- Schedules and clears a `window.setInterval` while the deadline is in the
  future.
- No network calls, no storage writes.

## Verification
- Run: `cd frontend && bun test`
