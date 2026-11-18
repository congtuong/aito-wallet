# Public Action Link

## Overview

The confirmation page behind every button in an email or Telegram message —
`/act/<token>`. It previews what the signed link will do, then executes it
once. No session is required: the token itself identifies the member, and the
backend re-checks their live membership before acting.

## Interface

- `ActionPage` (default export, `app/act/[token]/page.tsx`) — reads the token
  from the route, loads the preview, and renders one confirm button.
- `LABELS` — the button label per action id (`approve`, `reject`, `confirm`,
  `join`, `decline`).
- `failureMessage(error)` — maps backend action codes to user copy
  (`action_token_invalid`, `action_token_expired`, `action_already_used`,
  `action_superseded`, `action_actor_invalid`).
- `actionApi.preview(token)` / `actionApi.run(token)` — `lib/api/actions.ts`,
  the public GET/POST pair on `/api/notifications/actions/{token}`.
- `ActionPreview` — the preview shape, including the action union and the
  target type (`cash_out`, `transfer`, `settlement`, `event`).

## Invariants

- **Every action the backend can mint needs a label.** An id missing from the
  `ActionPreview["action"]` union or `LABELS` renders a blank button; adding a
  target (for example the event `join`/`decline`) means updating both.
- The preview is read-only and safe for mail clients that prefetch links; only
  the POST changes state, and it is one-shot.
- The page never derives authority from the URL: it sends the token and shows
  whatever the backend decides, including `action_superseded` when the target
  changed after the message was sent.
- The confirmation button explains the action before it runs — the preview's
  `description` comes from the owning spec, not from frontend copy.
- An expired, used, or superseded link tells the reader to open CourtPay; the
  page must never retry on its own.

## Side Effects

- `GET` loads the preview; `POST` executes the action in the backend
  transaction (vote, confirm receipt, approve/reject) and consumes the token.
- No cookies, storage, or analytics writes.

## Verification

- Run: `cd frontend && bun test`
