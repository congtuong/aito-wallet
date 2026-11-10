# courtpay/middleware

## Overview

Process-local rate limiting for the registration surface and the
member PIN-code endpoint. The limiter is a sliding-window counter keyed
by `(action, key)`; it is deliberately *not* a FastAPI middleware class
but a service object that the routers call directly, because those code
paths need an action-scoped bucket rather than a per-path one.

## Interface

- `RateLimiter` — Sliding-window limiter keyed by `(action, key)`. Process-local and thread-safe (guarded by a `threading.Lock`).
  - `check(action: str, key: str, limit: int, window_seconds: int) -> bool` — Return True if the call is allowed (and record it); False if rate-limited.
  - `reset() -> None` — Wipe all state. Intended for tests only.
- `limiter` — The module-level `RateLimiter` instance the registration route uses.
- `check_send_code(email: str) -> bool` — Bucket check for the "send verification code" action, keyed by email (limit `SEND_LIMIT = 5` per `SEND_WINDOW = 3600` seconds).
- `check_resend_code(email: str) -> bool` — Bucket check for the "resend code" action, keyed by email (limit `RESEND_LIMIT = 1` per `RESEND_WINDOW = 60` seconds).
- `SEND_LIMIT: int = 5`, `SEND_WINDOW: int = 3600` — Send-code bucket size and window, in seconds.
- `RESEND_LIMIT: int = 1`, `RESEND_WINDOW: int = 60` — Resend bucket size and window, in seconds.
- `_Bucket` — Internal per-key window state.

## Invariants

- The limiter is **process-local**. Its state is not shared between workers,
  so the effective limit is a per-process bound, not a global one. New
  surfaces that must hold across processes belong in Redis.
- The send bucket and the resend bucket are independent: exhausting the
  resend bucket does not consume the send bucket.
- A failed check consumes no unit of the window.
- The resend bucket is deliberately tighter than the send bucket (1 per
  minute vs 5 per hour) because a resend replaces an already-issued code.

## Side Effects

- Mutates in-process memory (the sliding-window counters). No disk, network
  or database access.
- The registration router and the member PIN-code route
  (`POST /api/tenants/{tenant_id}/members/me/pin/code`) call these
  helpers synchronously from the request path; the `resend_code` bucket
  is shared by both.

## Verification

- Run: `cd backend && uv run pytest`
