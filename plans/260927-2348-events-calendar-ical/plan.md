---
title: Events Calendar (A) + iCal feed (B)
date: 2026-09-27
slug: events-calendar-ical
priority: high
---

# Events Calendar + iCal Feed

Two add-ons for the Events feature delivered in `plans/260927-2135-events`:

- **A. Month-grid calendar view** — pure CSS grid, lightweight, vi/en, no drag-create.
- **B. iCal (RFC-5545) feed export per tenant** — subscribe URL that auto-refreshes RSVP state.

A comes first per user direction.

## Non-goals
- Drag-to-create / drag-to-resize on calendar blocks.
- Week / day / multi-week views. Month grid + agenda list is enough; week/day views can come later.
- Push notifications when feed updates (RFC-7986 webhooks).
- ICS file per-event — one tenant-wide subscription feed is sufficient.

## Architecture decisions

| Decision | Choice | Why |
|---|---|---|
| Calendar library | None — custom CSS grid in `lib/events-calendar.tsx` | Already 8 deps for feature; `react-big-calendar` adds ~80kb gz + SSR friction. Grid is trivial: 7 cols × 5–6 rows with absolutely-positioned event blocks per day cell. |
| Event block interaction | Click → push to `/events/{id}` (existing detail page) | Reuse existing detail routing; popover would be duplicate surface. |
| Calendar route | `/t/{tenantId}/calendar` sibling to `/events` | Keeps list-vs-calendar as a switch in the page header rather than burying calendar under events. Avoids URL conflict with `/events/[id]` detail. |
| Locale | Reuse `useLocale()` + i18n keys (`events.calendar.*`) | Same pattern as existing events. |
| iCal auth | None — token in URL: `GET /api/tenants/{id}/events.ics?token={share_token}` | Apple/Google/Outlook all accept token query params for calendar subscriptions. Reuse a per-tenant `share_token` issued at tenant creation (similar to `invite_code`). |
| Share token model | Add `share_token: uuid` column on tenants, populated on insert. Allow rotation via `POST /tenants/{id}/share-token/rotate` (returns new token, invalidates old) | Single secret per tenant; rotation gives revocation. |
| iCal filtering | All events whose status ≠ `cancelled` | `open | voting_closed | converted` is visible to subscribers — cancellations shouldn't surprise subscribers. |
| Frontend subscribe UI | "Subscribe" button in `/calendar` header → opens modal with feed URL + copy-to-clipboard + "Open in Google Calendar" deep link | No device-side template injection; let user pick. |

## Phasing

| Phase | Output | Verification |
|-------|--------|--------------|
| **01 — iCal backend** | Migration 018 adds `tenants.share_token` + endpoint `GET /api/tenants/{id}/events.ics` returning RFC-5545 feed; rotate endpoint; copy-of-state preserved | `uv run pytest tests/test_ical.py` passes (10+ cases); `uv run ruff check` clean |
| **02 — Calendar frontend** | `<EventsCalendar>` component (month grid + agenda, locale-aware); `/t/{tenantId}/calendar` route; click → detail push | `bun run build` exits 0; new page renders in Playwright smoke |
| **03 — UX glue** | `/events` header adds Calendar ↔ List toggle; calendar header shows Subscribe modal with copy button + Google/Apple deep links; i18n keys (vi/en) | Visual check on dev server; locale switch verified |
| **04 — MCP + verification** | MCP tool `event_subscribe_url(tenant_id)` returns the feed URL; MCP tests stay 120+; docker rebuild + restart backend + frontend + MCP; alembic 018 runs in container | All checks green; manual smoke hit `/api/tenants/{id}/events.ics` |

## File ownership

- **Backend**: `backend/alembic/versions/018_add_tenant_share_token.py`, `backend/app/services/events/ical.py` (new), `backend/app/routers/ical.py` (new), `backend/tests/test_ical.py` (new), backend `app/main.py` register router.
- **Frontend**: `frontend/components/events/EventsCalendar.tsx` (new), `frontend/lib/hooks/use-events-by-month.ts` (new), `frontend/lib/i18n/locales/{en,vi}/events.ts` (extend), `frontend/app/(app)/t/[tenantId]/calendar/page.tsx` (new), update `frontend/app/(app)/t/[tenantId]/events/page.tsx` (add Calendar/List toggle), `frontend/components/events/SubscribeIcalDialog.tsx` (new).

## Risks

| Risk | Mitigation |
|---|---|
| ICS RFC-5545 compliance broken by subtle escaping | Generate via library (`icalendar` Python pkg) not string templating. Pin date format to UTC. |
| Token leakage via logs | Log URL without query string. Add obfuscation note in token rotation doc. |
| Timezone confusion | Backend stores timestamptz; render with user's browser locale; show TZ in event detail + ICS DTSTART with `TZID` from host tenant. For now, store + emit UTC, label "UTC" until tenant TZ setting ships. |
| Calendar grid overflow with many same-day events | Show `+N more` chip on cell overflow; agenda list below grid is the scroll container for full list. |
| react-big-calendar peer dep would touch `package.json` beyond calendar | Pure CSS grid approach avoids all `package.json` edits. |

## Acceptance

- A11y: month grid uses `<button>` cells with `aria-label`, agenda list is `<ul>`.
- Build: `bun run build` exits 0; `cd backend && uv run pytest` exits 0; `cd mcp && uv run pytest` exits 0 (preserving 120 baseline); ruff clean on new files.
- Docker: `docker compose up -d backend frontend mcp` after rebuild — all healthy, alembic 018 applied.
- Manual: `/t/{tenantId}/calendar` shows month grid with events positioned at their start_time; click event block → navigates to detail; Subscribe modal shows URL `https://{host}/api/tenants/{id}/events.ics?token={share_token}`; URL returns valid ICS when called.
