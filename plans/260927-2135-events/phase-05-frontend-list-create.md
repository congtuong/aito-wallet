---
phase: 05
title: Frontend list + create pages
depends_on:
  - phase-04-frontend-foundation
files_added:
  - frontend/app/(app)/t/[tenantId]/events/page.tsx
  - frontend/app/(app)/t/[tenantId]/events/new/page.tsx
  - frontend/components/events/EventsListView.tsx
  - frontend/components/events/EventCreateForm.tsx
  - frontend/components/events/EventStatusPill.tsx
files_edited:
  - frontend/components/dashboard/QuickActionsCard.tsx  # done in phase-04 (create event tile)
---

# Phase 05 — Frontend list + create

## Goal

Two pages (list, create) + three components. Detail page + convert dialog = phase 06.

## File-by-file

### `frontend/components/events/EventStatusPill.tsx` (NEW)

```tsx
"use client";
import { Badge } from "@/lib/ui/badge";
import { useLocale } from "@/lib/context/locale-context";
import type { EventListResponse } from "@/lib/types";

// Map status -> variant + label key
const STATUS_MAP = {
  open: { variant: "default", key: "events.status.open" },
  voting_closed: { variant: "secondary", key: "events.status.votingClosed" },
  converted: { variant: "outline", key: "events.status.converted" },
  cancelled: { variant: "destructive", key: "events.status.cancelled" },
} as const;

export function EventStatusPill({ status }: { status: EventListResponse["status"] }) {
  const { t } = useLocale();
  const cfg = STATUS_MAP[status];
  return (
    <Badge variant={cfg.variant} className="rounded-md text-[10px] px-1.5 py-0 h-4 capitalize">
      {t(cfg.key)}
    </Badge>
  );
}
```

### `frontend/components/events/EventsListView.tsx` (NEW)

Pattern mirrors `frontend/components/finance/RecurringTab.tsx` (Card list with header summary + grid of cards). Receives:

```ts
interface Props {
  events: EventListResponse[]
  loading: boolean
  onSelect: (id: string) => void
  emptyCta: React.ReactNode
}
```

Each card renders:

- Title + `EventStatusPill`
- `vote_count` voters + `created_by_name`
- `event_date` formatted via `toIntlLocale`
- `location`
- Hover border-primary, click → `onSelect(id)`

Empty state: `EmptyState` with `events.empty.title` + body, plus the `emptyCta` (New event button).

Loading state: `Loader2` spinner matching recurring tab.

### `frontend/components/events/EventCreateForm.tsx` (NEW)

Pattern mirrors `frontend/components/MemberForm.tsx` (input groups + Save/Cancel footer). Fields:

- `title` — required text input
- `description` — textarea
- `event_date` — datetime-local input (convert to ISO string on submit)
- `location` — text input

Submit handler:

```ts
async function onSubmit(formData) {
  const payload: EventCreate = {
    title: formData.title.trim(),
    description: formData.description?.trim() || null,
    event_date: formData.event_date ? new Date(formData.event_date).toISOString() : null,
    location: formData.location?.trim() || null,
  }
  await eventApi.create(tenantId, payload)
  onCreated()
}
```

Validation: title required (1-200 chars). Show inline error.

### `frontend/app/(app)/t/[tenantId]/events/page.tsx` (NEW)

Pattern mirrors `frontend/app/(app)/t/[tenantId]/members/page.tsx` (header card + list view + dialogs). Structure:

- Header: title `events.title`, subtitle `events.subtitle`, view-toggle (Open / Closed / Converted / All), `+ New event` button → navigates to `/events/new`.
- Tabs: `TabTransition` wrapper.
- Body: `usePaginatedData<EventListResponse>` with `eventApi.list(tenantId, { status, page, page_size })`.
- List: `<EventsListView ... onSelect={(id) => router.push(`/t/${tenantId}/events/${id}`)} />`
- Pagination: `<PaginationControls ... />`
- GSAP intro: mirror `members/page.tsx` `useEffect` (header from y=-20, sections from y=20, stagger 0.08).

### `frontend/app/(app)/t/[tenantId]/events/new/page.tsx` (NEW)

Pattern mirrors `frontend/app/(app)/t/[tenantId]/members/new/page.tsx`. Structure:

- Header card with back link to `/t/{tenantId}/events` and title `events.form.submitCreate`.
- `<EventCreateForm tenantId onCreated={() => router.push(`/t/${tenantId}/events`)} onCancel={() => router.back()} />`
- Wrap in `Suspense` (per Next 16 + React 19 convention seen in `finance/page.tsx`).

## Acceptance

- [ ] Navigate to `/t/{tenantId}/events` shows empty state + CTA
- [ ] Create event → toast → list shows new event
- [ ] Click card → routes to detail page (phase 06 builds it; this phase only navigates)
- [ ] `cd frontend && bun run lint` exits 0
- [ ] `cd frontend && bun run build` exits 0
