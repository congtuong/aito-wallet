# Event Notifications

What members receive when a group event is created or nudged, and how they
answer without opening the app.

## Who is notified

- **Creating an event** sends one `event_created` notification to every
  active member **except the creator**. The creator just acted; their own
  inbox stays empty by design.
- **"Gửi thông báo"** in the event sheet sends `event_reminder` to the same
  audience (host/admin only, `POST /api/tenants/{tenant}/events/{id}/notify`).
  Repeating it sends again.
- Archived members are never notified. A ghost member (no account) can only
  receive the in-app copy and only sees it in the share portal — the app bell
  lists account members.
- Converted/cancelled events cannot be nudged, and a reminder after voting
  closes no longer invites an RSVP.

## Channels

In-app is always written. Telegram and email are added only when the
recipient enabled the channel **and** it can actually reach them (private
Telegram link + bot token; account email + SMTP enabled). The notify response
reports what was queued:

```json
{"notified": 3, "in_app": 3, "telegram": 0, "email": 1}
```

Queuing is not delivery: an ARQ cron (`process_notification_outbox`, see
`backend/courtpay/tasks/worker.py`) drains the outbox. If `email` is 1 but no
mail arrived, inspect `notifications.delivery_status` and the worker logs —
see [Troubleshooting](#troubleshooting).

## Answering from a notification

- **In-app / portal bell** — `Tham gia` / `Không tham gia` call the ordinary
  authenticated vote endpoints with the reader's own session. Only members
  with an account get the buttons; ghosts get the link.
- **Email / Telegram** — the same two buttons are signed `/act/<token>` links
  from the action-token system. They work for 30 days, once: using one
  revokes the member's other link on that event. A link is refused
  (`action_superseded`) if the event's title/time/location/status changed
  after it was sent.
- The confirmation page is `frontend/app/act/[token]`; it previews what the
  button will do before executing it.
- `decline` records an explicit "no" RSVP — it is not a retraction.

## Staff recording for silent members

Owners and admins can fill a missing RSVP from the event sheet's
"chưa phản hồi" column (✓ / ✗), and clear an answered row with the remove
button (member goes back to "chưa phản hồi"). Rules:

- staff only (`owner` / `admin` / `tenant_admin`); a plain member who created
  the event does not qualify;
- recording only fills a missing answer — a member's own vote is never
  overwritten (409); clearing deletes the answer (404 if there is none);
- only while voting is open (409 after closing), so the conversion's voter
  pool cannot change once the roster freezes.

## Where the pieces live

- Producer: `EventService._notify_members` / `notify_members` in
  `backend/courtpay/services/events/service.py`.
- Action specs and targets: `backend/courtpay/services/notifications/actions/specs.py`;
  execution: `.../executor.py`; minting gates: `.../store.py`.
- Email/Telegram copy: `backend/courtpay/services/notifications/dispatchers.py`.
- UI: `frontend/components/events/` (sheet, roster) and
  `frontend/app/act/[token]` (confirmation page).

## Troubleshooting

1. Check the notify response counts: `email: 0` means the channel was never
   queued (preference, address, or SMTP disabled), not that SMTP failed.
2. `delivery_status.<channel>`:
   - missing key → never queued;
   - `pending` with `attempts: 0` → not attempted yet (worker down, backlog,
     or wrong database — not proof of failure);
   - `failed`/`dead_letter` → read `last_error`; it may come from transport
     (SMTP/Telegram) or preparation (no email address, no Telegram link).
3. Members asking "I got nothing": confirm they are not the actor, that they
   have an account for the app bell, and that in-app was not filtered by
   "unread only".
