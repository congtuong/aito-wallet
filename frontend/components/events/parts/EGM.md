# Events Parts

## Overview
The sub-component layer of the events feature. It contains the day-panel grid
and its blocks, the event modal and its form body, the event conversion
dialog's field parts, and the pure layout / action helpers behind them.

## Interface
Layout constants and helpers:
- `HOURS` — `24` (rows in the day grid).
- `ROW_HEIGHT_PX` — `56`, the vertical pixels of one hour row.
- `LABEL_COL_PX` — `64`, the width of the hour-label gutter.
- `SNAP_MIN` — `15`, the drag snap granularity in minutes.
- `MIN_DURATION_MIN` — `30`, the minimum dragged event length.
- `STATUS_CLASSES` — the Tailwind classes for each event status
  (`open`, `voting_closed`, `converted`, `cancelled`).
- `minutesOfDay(d)` — local minutes from midnight (avoids UTC drift).
- `isSameLocalDay(a, b)` — local-calendar-day comparison.
- `DragPreview` — `{ startMin, endMin }` drag range.
- `dragRange(startMin, currentMin)` — the drag-to-create preview range, always
  at least `MIN_DURATION_MIN` long.
- `hourLabel(hour)` — formats an hour as a two-digit 24-hour number.

Event modal parts:
- `EventTranslator` — the translator function type for the modal.
- `EventModalActionDeps` — the dependency bag for the modal actions.
- `submitEventModal` / `deleteEventModal` — create/update and delete.
- `closeEventVoting` / `castEventVote` — voting lifecycle actions.
- `notifyEventModal` — re-send the event reminder to the other members; the
  host/admin-only button lives in `EventActionBar`.
- `EventVoterBreakdown` — staff (owner/admin) also gets one-tap ✓/✗ on each
  "chưa phản hồi" row, wired to `eventApi.setMemberVote`; hidden for plain
  members, including an event's own creator, and once voting is closed.
- `toLocalInput` / `toIso` — the datetime <-> local-input conversions.
- `formFromEvent` — build the form state from an existing event.
- `EventFormState` — the event form's state shape.
- `EMPTY_EVENT_FORM` — the blank form state.
- `STATUS_HEADER` — the per-status modal header copy.
- `EventModalHero`, `EventModalFormBody`, `EventModalFooter`,
  `EventFormFields`, `EventMetaCard`, `EventVoterBreakdown`, `EventActionBar`.

Day panel parts:
- `DayPanelHeader`, `DayPanelCreateButton`, `DayPanelGrid`, `DayPanelEventBlock`.

Convert dialog parts:
- `CONVERT_CATEGORIES` — the categories an event can be converted into.
- `ConvertEventHeader`, `ConvertTotalAmountField`, `ConvertSplitTypeField`,
  `ConvertSplitEditor`, `ConvertPaidByCategoryFields`, `ConvertDescriptionFields`,
  `ConvertDialogFooter`.

## Invariants
- All time maths uses **local** time. `minutesOfDay` reads `getHours()` /
  `getMinutes()` and never `toISOString()`, because the ISO conversion applies
  UTC and would shift every event by the timezone offset.
- `dragRange` normalises the anchor and the current pointer (lo/hi) and
  guarantees a minimum length of `MIN_DURATION_MIN`.
- `SNAP_MIN` is the granularity the drag is snapped to; the grid geometry
  (`HOURS`, `ROW_HEIGHT_PX`, `LABEL_COL_PX`) is the single source of truth for
  positioning — a part must not re-derive the pixel offsets.
- `STATUS_CLASSES` covers every status in the event type; a new status must be
  added there, and its opacities are tuned for both light and dark themes.
- `hourLabel` formats hours as a two-digit 24-hour number (`"00"`, `"06"`,
  `"18"`) so the panel looks identical in `vi-VN` and `en-US`.
- `formFromEvent` is the only path from an event into the form state, and
  `EMPTY_EVENT_FORM` is the only blank state — the modal must not build its
  own.
- The conversion dialog's split editor reuses the shared line-item contract,
  so a converted event produces an expense with the same shape as a manual one.
- The action helpers are dependency-injected through `EventModalActionDeps` and
  produce their user-facing strings through `EventTranslator`.
- The parts are presentational; they do not fetch data themselves.

## Side Effects
- The action helpers issue the event API calls (create, update, delete, close
  voting, vote) and surface failures through the `sonner` toast.
- `toIso` converts a local datetime input into the ISO string the API expects.
- No direct storage writes.

## Verification
- Run: `cd frontend && bun test`
