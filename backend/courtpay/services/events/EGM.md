# courtpay/services/events

> Domain rules: `docs/domain/events.md`. This file owns this package's symbols
> and local traps only.

## Overview

Event planning and RSVP. An event is a proposed activity that tenant
members vote on before the cost is committed; once voting closes, the host
can convert it into a `CashOut` with the voter pool as the participants.
The package also serves the public iCal feed for a tenant's calendar.

## Interface

### `routes.py` — router prefix `/api/tenants/{tenant_id}/events`, tag `events`

- `POST /api/tenants/{tenant_id}/events` → `EventDetailResponse` (201).
- `GET /api/tenants/{tenant_id}/events` → `PaginatedResponse[dict]`.
- `GET /api/tenants/{tenant_id}/events/{event_id}` → `EventDetailResponse`.
- `PATCH /api/tenants/{tenant_id}/events/{event_id}` → `EventDetailResponse`.
- `DELETE /api/tenants/{tenant_id}/events/{event_id}` — 204.
- `POST /api/tenants/{tenant_id}/events/{event_id}/close-voting` → `EventDetailResponse`.
- `POST /api/tenants/{tenant_id}/events/{event_id}/notify` → `EventNotifyResponse` — re-send a reminder to the tenant (host/admin only).
- `POST /api/tenants/{tenant_id}/events/{event_id}/vote` → `dict` (201) — cast an RSVP.
- `POST /api/tenants/{tenant_id}/events/{event_id}/votes` → `EventVoteResponse` (201) — host/admin records an RSVP for a member who has not answered (`member_id`, `vote_kind`); 409 when the member already answered or voting is closed.
- `DELETE /api/tenants/{tenant_id}/events/{event_id}/votes/{member_id}` — 204 — owner/admin clears a member's RSVP (back to "no response"); 409 once voting is closed, 404 when that member has no vote.
- `DELETE /api/tenants/{tenant_id}/events/{event_id}/vote` — 204 — retract your own RSVP.
- `GET /api/tenants/{tenant_id}/events/{event_id}/members` → `EventMemberRosterResponse` — every active tenant member with their vote (null `vote_kind` / `voted_at` for non-responders).
- `POST /api/tenants/{tenant_id}/events/{event_id}/convert` → `EventConvertResponse`.

### `ical_routes.py` — router prefix `/api/tenants`, tag `ical`

- `GET /api/tenants/{tenant_id}/events.ics` — public RFC-5545 feed; auth is the `token` query parameter matching the tenant's `share_token`.
- `GET /api/tenants/{tenant_id}/share-token` — return the tenant's share token. Admin only.
- `POST /api/tenants/{tenant_id}/share-token/rotate` — mint a new share token; the old one is immediately invalid. Admin only.
- `_require_admin`, `_get_service` — helpers.

### `service.py`

- `EventService`
  - `create(...)`, `list(...)`, `get(...)`, `get_for_member(...)`, `to_list_response(...)`
  - `update(...)`, `delete(...)`, `close_voting(...)`, `list_member_roster(...)`
- `_ensure_host_or_admin` — only the host or an admin may mutate an event.
- `_notify_created` — enqueue one `event_created` notification for every active
  member except the creator, inside the creation transaction.
- `notify_members(...)` — host/admin re-send: one `event_reminder` per active
  member except the caller; returns `{notified, in_app, telegram, email}`
  counts of what was actually queued per channel. Rejected for `cancelled`
  and `converted` events. Queuing is not delivery: the outbox worker sends.
- `record_vote_for_member(...)` — host/admin fills a missing RSVP; never
  overwrites an existing answer, and refuses once voting is closed. The
  unique `(event_id, voter_member_id)` index makes concurrent hosts safe.
- `remove_vote_for_member(...)` — host/admin clears an existing RSVP (drops it
  from the relationship, so the loaded collection stays correct); refuses
  once voting is closed.
- `_notify_members(...)` — shared enqueue loop for create + reminder.
- `_format_event_when` / `_event_created_message` — VN-time `HH:MM DD/MM` and
  the notification body copy.
- `_validate_time_range` — reject an event whose `end_time` precedes `start_time`.
- `_resolve_new_time_range` — resolve the effective start/end after applying an update payload.
- `_has_yes_vote` — true when the member has cast a `yes` vote.
- `_roster_item` — build one roster entry for a member, attaching their vote.

### `votes.py`

- `cast_vote(db, *, event_id, voter_member, vote_kind="yes")` — insert a vote row for the given member; idempotent on duplicate `(event_id, voter_member_id)`: an existing row's `vote_kind` is flipped rather than a second row inserted.
- `retract_vote(db, *, event_id, voter_member)` — delete the voter's row on an open event; idempotent.

### `conversion.py`

- `convert_to_cash_out(...)` — convert a voting-closed event into a `CashOut`. Returns `(event detail, cash_out_id)`.
- `_load_convertible_event`, `_ensure_may_convert` — load the event and assert the requester may convert it.
- `_validate_paid_by_member` — validate `paid_by_member_id` is a tenant member.
- `_validate_custom_split`, `_validate_percentage_split`, `_validate_split_math` — validate the split against the voter set and the total.
- `_resolve_split_parameters` — resolve the voter members (handles `host_pays_all`, which has no voters).
- `_build_line_items_data` — build the `CashOut` line-item payload for the event expense.
- `_dispatch_conversion_notifications` — dispatch notifications; best-effort, never blocks the conversion.

### `ical_feed.py`

- `IcalFeedService`
  - `get_tenant_by_share_token(...)`, `get_tenant(...)`, `list_active_events(...)`, `rotate_share_token(...)`
- `build_feed(events)` — emit the VCALENDAR body for the given events.
- `_ical_event(event)` — one VEVENT for one event.

## Invariants

- **Any verified tenant member may create an event; only the host or an
  admin may update or delete one, or convert it to a cash-out.** A
  member with role `owner`, `admin` or `tenant_admin` counts as an
  admin.
- **An event's end time never precedes its start time.** An update that
  would invert the range is rejected.
- **A vote is unique per `(event_id, voter_member_id)`.** Casting again
  flips the existing row; it never creates a second one.
- **Votes can only be cast or retracted while voting is open.** Closing the
  voting freezes the roster.
- **A conversion requires voting to be closed.** The conversion is
  host-only.
- **The split must match the voter set.** A custom split must cover exactly
  the voters; a percentage split must total 100% over exactly the voters.
  `host_pays_all` has no voters and therefore no split.
- **The public feed is authenticated by the share token.** The `token`
  query parameter must equal the tenant's `share_token`; rotating the token
  invalidates every existing feed URL immediately.
- **Cancelled events are excluded from the feed** — they no longer happen.
- **The iCal escaping is delegated to the `icalendar` library**, which
  handles commas, semicolons and newlines in `SUMMARY`, `DESCRIPTION` and
  `LOCATION` per RFC 5545.
- **Creating an event notifies the rest of the tenant.** One `event_created`
  row per active member (archived members and the creator excluded), written
  through `NotificationOutbox` inside the creation transaction. The row links
  to `/t/{tenant}/events` in the app and `/t/{tenant}/share/events/{id}` in
  the portal, and carries `in_app`, `telegram` and `email` channels subject to
  each member's preferences.
- **Members with an account get one-tap RSVP actions while voting is open.**
  `notif_metadata.actions` carries `join` (POST vote, `vote_kind=yes`) and
  `decline` (POST vote, `vote_kind=no`) against the ordinary authenticated
  endpoints, so the in-app renderer acts with the reader's own session. A
  closed event sends no actions — the vote route would 409 — and its reminder
  CTA reads "xem chi tiết sự kiện". Ghosts (no `user_id`) get no actions at
  all. Telegram/email show the link, not a tokenized RSVP button.
- **Only staff may answer for a member — and only a missing answer.**
  `POST .../votes` requires owner/admin (a plain member who created the event
  does not qualify), targets an active member of the same tenant, refuses an
  existing vote (409) and a closed event (409). The member's own RSVP always
  wins; it is never overwritten.
- **Only staff may clear a member's answer, and only while voting is open.**
  `DELETE .../votes/{member_id}` uses the same `_ensure_staff` gate, returns
  404 when the member has no vote, and 409 once voting is closed, so the
  conversion's voter pool cannot change after the roster freezes.
- **Only the host or an admin may re-send the reminder.** `POST .../notify`
  enqueues `event_reminder` rows to the same audience as creation (creator
  excluded), and refuses `cancelled` / `converted` events with 409. It is an
  explicit nudge, so repeat calls are allowed and send again.
- **Conversion notifications are best-effort.** A failed dispatch never
  fails the conversion.

## Side Effects

- Database reads and writes on `events` and `event_votes`.
- Creating an event inserts `notifications` rows for the other active members.
- A conversion creates a real `CashOut` with its line items and splits
  (through the cash-out service) and stamps the event's `converted_at`.
- Rotating the share token writes an `activity_logs` row for
  `share_token.rotated` (see `../activity_log.py`).
- Outbound network calls only through the notification dispatchers when a
  conversion notifies voters.

## Verification

- Run: `cd backend && uv run pytest`
