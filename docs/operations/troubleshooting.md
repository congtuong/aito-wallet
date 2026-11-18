# Troubleshooting

## A member got no notification

1. The **actor is excluded** from event notifications — the creator/host who
   clicked "notify" has an empty inbox by design.
2. Ghost members (no account) get in-app rows only, visible in the share
   portal, not in the app bell.
3. Check the notify response counts: `email: 0` means the channel was never
   queued (preference off, no address, or SMTP disabled) — not an SMTP failure.
4. Inspect `notifications.delivery_status`:
   - missing channel key → never queued;
   - `pending`, `attempts: 0` → not attempted yet (worker down, backlog, wrong
     database);
   - `failed`/`dead_letter` → read `last_error`; it may come from preparation
     (no email address, no Telegram link) or the transport.
5. Confirm the worker is running: it is the only sender of Telegram/email.

## Migrations fail on a fresh database

Use `python scripts/setup_db.py`. `alembic upgrade head` requires the base
schema that the bootstrap owns.

## `next build` fails with "Expected CommonJS module … function wrapper"

Bun is too old. Use Bun 1.4+.

## Frontend requests fail behind nginx / wrong API origin

The built image substitutes `NEXT_PUBLIC_API_URL` / `NEXT_PUBLIC_AGENTS_URL` at
container start; both must be set in the server `.env` (or left blank to use
relative paths through nginx).

## Assistant calls a nonexistent tool/parameter

The skill prose drifted from the MCP catalogue. Run
`python scripts/run_harness.py check-rules` in `agents/` and fix the skill or
the tool; a stale name silently removes the capability.

## Action link says "nội dung đã thay đổi" (superseded)

The target changed after the message was sent (amount/split for money; title,
status, time or location for events). The member must open the app for the
current version. Links are also one-use and expire after 30 days.
