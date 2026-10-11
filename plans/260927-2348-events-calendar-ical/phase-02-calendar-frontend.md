---
phase: 02
title: Calendar frontend — month grid + agenda + new route
depends: [01]
estimated_effort: medium
---

## Outcome
Google Calendar-style month grid at `/t/{tenantId}/calendar`. Click event block → push to detail page. Locale-aware (vi/en).

## Scope
- `frontend/components/events/EventsCalendar.tsx` — pure presentational component (no data fetching):
  - Props: `{events: EventListResponse[], locale: 'vi' | 'en', monthAnchor?: Date}` (default = today).
  - Renders month grid: header row (Mon..Sun names via locale Intl), 6×7 grid of day cells; each cell shows day number + up to 3 event chips + `+N more` if overflow.
  - Month nav: prev / next / today buttons (anchored to month, navigate Intl-friendly).
  - Agenda list below grid: events of currently-viewed month, grouped by day, each → `Link` to `/t/{tenantId}/events/{id}`.
  - Empty cells dimmed (out-of-month dates).
  - `useGSAP` intro stagger: header + nav (no per-cell animation — too many).
  - Mobile: grid becomes 3-col with truncated chips.
- `frontend/lib/hooks/use-events-by-month.ts` — `useEventsByMonth(tenantId: string, monthAnchor: Date): {events, isLoading}` — calls `eventApi.list(tenantId, undefined, page=1, pageSize=200)` then filters by month in client (acceptable: tenant won't have >50 events/month). Future: backend `range_from`/`range_to` params if perf is an issue.
- `frontend/app/(app)/t/[tenantId]/calendar/page.tsx` — server component for nav + locale, wraps `<EventsCalendar>` in client component fetch hook.
- `frontend/lib/i18n/locales/{en,vi}/events.ts` — extend with `events.calendar.*` keys:
  - `events.calendar.title` "Calendar" / "Lịch"
  - `events.calendar.today` "Today" / "Hôm nay"
  - `events.calendar.previous` "Previous month" / "Tháng trước"
  - `events.calendar.next` "Next month" / "Tháng sau"
  - `events.calendar.agenda` "Agenda" / "Lịch trình"
  - `events.calendar.moreChip` "+{n} more" / "+{n} khác"
  - `events.calendar.emptyDay` "Nothing scheduled" / "Chưa có lịch"
  - `events.calendar.allDay` (only if all-day events land later) — skip for v1
  - `events.calendar.weekdayShort` array `['Mon','Tue',...]` / `['T2','T3',...]`

## Files
- `frontend/components/events/EventsCalendar.tsx` — new.
- `frontend/lib/hooks/use-events-by-month.ts` — new.
- `frontend/app/(app)/t/[tenantId]/calendar/page.tsx` — new.
- `frontend/lib/i18n/locales/en/events.ts` — edit.
- `frontend/lib/i18n/locales/vi/events.ts` — edit.

## Implementation notes
- Grid is a CSS `<div role="grid">` with row gap 0; each cell `<button>` for a11y. `aria-current="date"` on today.
- Use `date-fns` (already in project per Common Patterns → no, add it) OR plain `Date` + `Intl.DateTimeFormat`. Prefer plain `Date` to avoid a new dep — methods needed: `getDate`, `getDay`, `getMonth`, `getYear`, `new Date(y, m, 1)`, locale `vi-VN` / `en-US` for day + month names.
- Chip color by status: open=default, voting_closed=secondary, converted=outline (same map as `EventStatusPill`).
- Click chip: `useRouter().push(\`/t/\${tenantId}/events/\${id}\`)`.

## Verification
```bash
cd frontend
bun run build
bun test components/events/__tests__/EventsCalendar.test.tsx  # if added
```

Visual smoke (dev server or prod):
- Open `/t/{tenantId}/calendar` — month grid renders, today highlighted, navigation works.
- Click event chip → navigates to detail page.
- Switch locale to `vi` — month names + day headers translate.

## Tests
- `frontend/components/events/__tests__/EventsCalendar.test.tsx` — uses test fixtures:
  - Renders 7 weekday headers + 35–42 day cells.
  - Today cell has `aria-current="date"`.
  - Events sorted onto correct cells by `start_time`.
  - Click on chip navigates (mock `useRouter`).
  - `+N more` shown when cell has >3 events.

## Acceptance
- `bun run build` exits 0.
- Component tests pass.
- Visual smoke matches Google Calendar layout intent.
