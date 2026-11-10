# Share

## Overview
The public share portal's in-app surfaces — the guests who join a group through
a share link and authenticate with a PIN. It currently holds the lockout notice
shown when too many wrong PIN attempts lock the portal.

## Interface
- `LockoutCountdown` — the persistent lockout banner; props `durationSeconds`
  (defaults to 15 minutes), optional `lockedAt`, optional `adminContact`
  (`{ type: "email" | "phone", value }`), optional `onExpire`.
- Subdirectory: [Hooks](./hooks/EGM.md) — the `useCountdown` hook.

## Invariants
- The lock window defaults to **15 minutes** because the backend does not
  surface a `retry_after` for the 423 ghost lockout. A caller must pass an
  explicit `durationSeconds` once the API starts returning a value, rather than
  the component guessing a different default.
- The remaining time is rendered as `MM:SS`, which is more legible than
  "X minutes" for the short 5–15 minute windows.
- When `adminContact` is absent, the notice must **not** render a clickable
  contact link — a locked-out guest must never be pointed at a generic address.
  The recovery path is still explained inline.
- `onExpire` fires once, when the countdown reaches zero; the parent typically
  re-enables the PIN form.
- A missing `lockedAt` is interpreted as "the lock started now", so the
  countdown starts from the full duration.
- The banner replaces a transient toast: the recovery path has to stay visible
  on the form itself, not in a message the guest has to remember.

## Side Effects
- Runs the countdown interval through the shared hook; no network calls and no
  storage writes.

## Verification
- Run: `cd frontend && bun test`
