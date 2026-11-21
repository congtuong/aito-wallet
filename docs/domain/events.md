# Events

Planning + RSVP flow that can become an expense.

## Lifecycle

`open` (RSVP window) → `voting_closed` → `converted` (expense created).
`cancelled` exists in the DB but there is no update/cancel tool exposed to the
assistant; the app sheet owns edit/delete.

## Rules

- Any verified member may create an event. The **creator is the host**; host or
  admin may update/delete/close/convert it.
- End time never precedes start time.
- One vote per `(event_id, voter_member_id)`; casting again flips the row.
  Votes only while `open`; closing freezes the roster.
- Conversion requires voting closed, host-only, and the split must match the
  voter set (custom covers exactly the voters; percentage totals 100%;
  `host_pays_all` has no voters and no split).
- **Staff may record a missing RSVP** (`POST .../votes`): owner/admin only —
  a plain member who created the event does not qualify — only while open and
  only when the member has not answered. The member's own answer is never
  overwritten (409) and the unique `(event, member)` index makes concurrent
  hosts safe.
- **Staff may clear an answer** (`DELETE .../votes/{member_id}`): same
  owner/admin gate and same open-only window. Deleting the row puts the member
  back in "no response", so a correction can be made before voting closes —
  and a cleared `yes` no longer appears in the conversion's voter pool.
- The public iCal feed is authenticated by the tenant `share_token`; rotating
  it invalidates every feed URL. Cancelled events are excluded.

## Notifications produced by events

- **Create** → one `event_created` per active member except the creator, in the
  same transaction. Channels per recipient preference; see
  [notifications.md](notifications.md).
- **Notify button** (`POST .../notify`, host/admin) → `event_reminder` to the
  same audience; repeatable; refused for cancelled/converted events.
- Rows carry `event_status` and deep links: app `/t/{tenant}/events`, portal
  `/t/{tenant}/share/events/{id}` (the portal must keep the id to open the
  detail).
- Account members get one-tap actions while `open`: `join` (`vote_kind=yes`) /
  `decline` (`vote_kind=no`) against the authenticated vote endpoints in-app,
  and signed `/act` buttons in email/Telegram. Closed events and ghosts get no
  actions.
- Email copy for events is an invitation, not a bill: CTA is "xem và điểm danh"
  while open, "xem chi tiết sự kiện" once closed; no amount/QR block.

## Where the code lives

Producer: `backend/courtpay/services/events/service.py`. Rules: `votes.py`,
`conversion.py`, `ical_feed.py`, router `routes.py`. UI:
`frontend/components/events/`, portal `components/share/parts/PortalEventDetail.tsx`.
Action wiring: `services/notifications/actions/{specs,store,executor}.py`.
User guide: [../features/event-notifications.md](../features/event-notifications.md).
