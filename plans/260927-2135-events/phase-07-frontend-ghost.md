---
phase: 07
title: Frontend ghost event portal page
depends_on:
  - phase-04-frontend-foundation
files_added:
  - frontend/app/(public)/t/[tenantId]/share/events/[id]/page.tsx
files_edited:
  - frontend/app/(public)/t/[tenantId]/share/page.tsx
---

# Phase 07 — Ghost event page

## Goal

Extend the ghost share portal with an event detail page. Ghost can view event + cast/retract vote (after PIN auth).

## File-by-file

### `frontend/app/(public)/t/[tenantId]/share/events/[id]/page.tsx` (NEW)

Pattern mirrors `frontend/app/(public)/t/[tenantId]/share/dashboard/page.tsx` (sticky header + content cards + GSAP intro).

Layout:

- Sticky header: ghost member name (from `ghostApi.getMe`), Logout button (reuse `handleLogout` from dashboard), back link to `/t/{tenantId}/share`.
- Event card: title, description, date, location, status pill, voter count.
- Vote action:
  - If `my_vote` is null → `Join this event` button → `ghostEventApi.vote(eventId)` → refetch.
  - If `my_vote` exists → `You've joined` badge + `Leave event` button → `ghostEventApi.unvote(eventId)` → refetch.
- "Voters" section: count only (no individual names — privacy). Show avatars / count.

PIN re-auth: if `ghostEventApi.vote` returns 401, push to `/t/{tenantId}/share` to re-authenticate.

GSAP intro: similar timeline as ghost dashboard (4 staggered sections from y=20).

Data loading:

```ts
const [view, setView] = useState<EventPublicView | null>(null)
const [loading, setLoading] = useState(true)
const refresh = useCallback(() => {
  setLoading(true)
  ghostEventApi.get(eventId)
    .then(setView)
    .catch((err) => {
      console.error(err)
      toast.error(t('ghost.portal.couldNotLoad'))
      router.push(`/t/${tenantId}/share`)
    })
    .finally(() => setLoading(false))
}, [eventId, tenantId])
useEffect(() => { refresh() }, [refresh])
```

Reuse i18n keys under `events.ghost.*` from phase 04.

### `frontend/app/(public)/t/[tenantId]/share/page.tsx` (EDIT)

Add a link to events from the ghost dashboard. Pattern: add a card or list entry under existing member info. Read current file first; likely minimal edit (one card or row that lists "Events I'm invited to" with a fetch to `eventApi.list(tenantId)` filtered to `status='open'`).

Scope v1: surface a "View event" link inside the share dashboard when the ghost has voted on any open event. Defer dedicated events list page for ghosts (no clear UX without tenant-wide list — out of scope).

**Minimal edit**: if the file already shows pending transfers / debits, append a new section "Events" that lists events where the current ghost member has voted (no additional API call needed — derive from `transferApi` style list endpoint or add `GET /api/ghost/events/me` to backend later). For v1, just link to this detail page when ghost clicks a deep link from notification. The deep link format: `/t/{tenant_id}/share/events/{event_id}`.

## Acceptance

- [ ] Ghost signs in via PIN
- [ ] Navigates to `/t/{tenantId}/share/events/{id}`
- [ ] Page shows event + voters count
- [ ] Click `Join` → API call → UI updates to `Joined`
- [ ] Click `Leave` → API call → UI updates to `Join`
- [ ] `cd frontend && bun run lint` exits 0
- [ ] `cd frontend && bun run build` exits 0
