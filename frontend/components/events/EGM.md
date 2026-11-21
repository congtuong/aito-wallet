# Events

## Overview
The event calendar feature. It lets a group schedule an event, collect votes
from its members, close the voting, and convert the event into an expense with
the split the members agreed on.

## Interface
- `EventsCalendar` — the calendar region (month grid plus the day panel).
- `DayPanel` — the per-day view with the drag-to-create hour grid.
- `EventModal` — the create / view event dialog; `EventModalMode` selects
  between `"create"` and `"view"`. Editing an existing event is a separate
  `editing` prop — `"view"` is read-only unless `editing` is set.
- `ConvertEventDialog` — the dialog that converts an event into an expense.
- `SubscribeIcalDialog` — the dialog that produces an iCal subscription URL.
- `EventStatusPill` — the status chip of an event.
- `EventModalMode` — the modal's mode discriminator: `"create" | "view"`.
- Subdirectories:
  - [API Client](./api/) — the `eventApi` and `shareTokenApi` transports.
  - [Hooks](./hooks/) — the delayed-unmount hook.
  - [Parts](./parts/) — the grid, modal, and conversion sub-components.
  - [Types](./types/) — the event request/response shapes.
  - [UI](./ui/) — the feature's local textarea primitive.

## Invariants
- All calendar time maths is **local** time; an event's position on the grid
  is derived from `getHours()` / `getMinutes()`, never from `toISOString()`.
- The grid geometry (`HOURS`, `ROW_HEIGHT_PX`, `LABEL_COL_PX`, `SNAP_MIN`,
  `MIN_DURATION_MIN`) is the single source of truth for positioning; a
  sub-component must not re-derive the offsets.
- A drag-created event is always at least `MIN_DURATION_MIN` long and snaps to
  `SNAP_MIN` granularity.
- Voting can only be cast while the event status is `open`; once voting is
  closed the vote controls disappear.
- **Only staff (`owner`/`admin`/`tenant_admin`) may record or clear another
  member's RSVP**, and only while voting is open. Recording only fills a
  missing answer — the member's own vote is never overwritten — while the
  remove control on an answered row deletes it and puts the member back in
  "chưa phản hồi". `EventVoterBreakdown` shows ✓/✗ on pending rows and the
  remove action on answered rows; a plain member who created the event does
  not get either.
- Event notifications deep-link to `/t/{tenant}/share/events/{id}`; the portal
  must keep that id so the detail opens instead of the bare list.
- Converting an event is the only path that creates an expense from an event,
  and the resulting expense reuses the shared line-item contract.
- The event modal's form state is built only through `formFromEvent` /
  `EMPTY_EVENT_FORM`.
- The day panel stays mounted for the grace period after it is hidden so the
  panel's exit animation can play.

## Side Effects
- Issues the event API calls (list, create, update, delete, close voting, vote,
  unvote, list members, notify, set/remove a member's vote, convert) and the
  share-token rotate call.
- `SubscribeIcalDialog` copies the iCal URL to the clipboard on request.
- Surfaces failures through the `sonner` toast.
- The calendar animates with GSAP and honours the reduced-motion preference.

## Verification
- Run: `cd frontend && bun test`
