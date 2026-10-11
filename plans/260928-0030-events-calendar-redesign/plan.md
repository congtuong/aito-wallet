# Events — single-page calendar redesign

## Outcome
Single `/calendar` page with Google Calendar-style grid + day timeline. All CRUD via one unified modal. No tab/list toggle. Mobile-friendly.

## Decisions (locked with user)
- Route: `/calendar` is the canonical page. `/events` redirects there.
- Day timeline: side panel on click. Mobile: bottom sheet.
- Status filter: multi-select chips above grid (drop 4-tab segmented control).
- Modal: ONE unified EventModal for create + edit + view + delete + vote. ConvertModal stays separate (domain-specific).
- Nav entry: rename `/events` → `/calendar` (keep `common.events` label).

## Files

### New
- `frontend/components/events/EventModal.tsx` — unified CRUD modal (mode: 'create' | 'edit' | 'view'). Single form, action buttons swap per mode.
- `frontend/components/events/DayPanel.tsx` — right-side agenda panel (drawer on mobile). Lists events of selected day with time + title + status pill.

### Delete
- `frontend/components/events/EventsViewToggle.tsx` — no longer needed (single page).
- `frontend/components/events/EventsListView.tsx` — replaced by DayPanel agenda list.

### Modify
- `frontend/app/(app)/t/[tenantId]/calendar/page.tsx` — full redesign. Grid + day panel + status chips + Subscribe + modal orchestration.
- `frontend/app/(app)/t/[tenantId]/events/page.tsx` — redirect to `/calendar` (1-line file).
- `frontend/components/events/EventsCalendar.tsx` — expose `onDaySelect(date)` + `onEventClick(ev)` props + status color dot per chip. Strip the in-component agenda (moved to DayPanel).
- `frontend/lib/nav-config.ts` — change `tenantNavItems` href from `/events` to `/calendar`.
- `frontend/lib/hooks/use-events-by-month.ts` — extend signature to accept status filter (chip set). Fetch all (page_size=200), filter client by month AND status set.
- `frontend/lib/i18n/locales/{en,vi}/events.ts` — add: `events.statusFilter.*`, `events.modal.*` (title labels, submit/cancel/close, fields), `events.dayPanel.*` (heading "Agenda", "Create event", "No events"), drop unused tab keys.

### Keep
- `SubscribeIcalDialog.tsx` — unchanged, reused on `/calendar` header.
- `useEventsByMonth.ts` — extended only.

## Modal design (unified)
Props: `{ open, mode, initialEvent?, onClose, onSaved }`.

Fields:
- title (text, required)
- description (textarea, optional)
- start_time (datetime-local, optional but recommended)
- end_time (datetime-local, optional, must be ≥ start_time)
- location (text, optional)

Modes:
- **create**: empty form, "Create" button. Cancelled → toast.
- **edit**: prefilled from `initialEvent`. "Save" / "Delete" / "Close voting" (if status === 'open' && requester is host/admin) buttons.
- **view**: prefilled, fields read-only. "Edit" / "Delete" / "Close voting" / "Vote" / "Retract vote" actions (gated by status + role).

Convert-to-expense stays in the existing `ConvertEventDialog` — triggered from edit/view mode action bar.

## Day panel design
Props: `{ selectedDate, events, onClose, onEventClick, onCreateClick }`.

Layout:
- Header: weekday + day number + month ("Mon, Sep 28"). Close button.
- "Create event" CTA below header.
- Scrollable event list (cards): time (start–end), title, status pill, host.
- Empty state: "Nothing scheduled" + create CTA.

Mobile: slides up as bottom sheet (full-height).

## Status chips
Above grid: `[All] [Open] [Voting closed] [Converted] [Cancelled]` — multi-select. "All" deselects all (or selects all). Each chip uses the existing status color.

## Verification
- `bun run build` clean.
- Click day cell → panel opens.
- Click event chip in grid OR in panel → modal opens in view mode.
- Switch modal to edit → save updates event.
- Click "New event" → modal opens in create mode, save creates event.
- Status chip click filters calendar + panel.
- Mobile viewport (375px): panel becomes bottom sheet, grid scrolls horizontally.

## Non-goals
- Drag-resize events (defer).
- All-day event lane (defer — current model has no all-day concept).
- Recurring events (separate feature, not in scope).
- Backend changes (none needed — existing endpoints cover all CRUD).
