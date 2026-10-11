# Phase 8 — Notifications: Master-detail slide-over

**Goal**: Refactor `(app)/notifications/page.tsx` in place (root path, NOT under tenant — per validation decision 1). Add SlideOver for detail. No route deletes — `[id]/` sub-route does not exist. LOC 257→~150.

**Skills invoked**:
- `ak-frontend-design` (`motion-craft.md` §1 layout-change duration for slide-over)
- `ak-react-best-practices` (`rules/rendering-activity.md` — `<Activity>` for SlideOver detail)

**Files touched**: ~3. 1 page refactored.

---

## Tasks

### T8.1 — Refactor `(app)/notifications/page.tsx` in place

Read the existing file at `frontend/app/(app)/notifications/page.tsx` (note: ROOT path, not under `t/[tenantId]/`). Tenant is read via `useCurrentTenant()` hook. No route moves.

```bash
wc -l frontend/app/\(app\)/notifications/page.tsx   # 257 expected
ls frontend/app/\(app\)/notifications/                # confirm: only page.tsx + possibly test
```

### T8.2 — Notifications page with slide-over

`frontend/app/(app)/notifications/page.tsx` (root path):

```tsx
"use client";
import { useState } from "react";
import { SlideOver } from "@/components/motion/SlideOver";
import { useNotifications } from "@/lib/hooks/use-notifications";

export default function NotificationsPage() {
  const { items, markRead, isLoading } = useNotifications();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const selected = items.find((n) => n.id === selectedId);

  return (
    <div className="max-w-3xl mx-auto px-4 py-6 space-y-4">
      <h1 className="text-lg font-semibold">{t("notifications.title")}</h1>

      {items.length === 0
        ? <EmptyState cta={t("action.newExpense")} href="../cash-out/new" />
        : <ul className="divide-y border rounded-md">
            {items.map((n) => (
              <li
                key={n.id}
                onClick={() => { setSelectedId(n.id); if (!n.read) markRead(n.id); }}
                className={`p-3 cursor-pointer hover:bg-muted/50 transition-colors ${!n.read ? "bg-primary/5 font-medium" : ""}`}
              >
                <div className="text-sm">{n.title}</div>
                <div className="text-xs text-muted-foreground">{n.preview}</div>
              </li>
            ))}
          </ul>
      }

      <SlideOver open={selectedId !== null} onClose={() => setSelectedId(null)} side="right">
        {selected && <NotificationDetail notification={selected} />}
      </SlideOver>
    </div>
  );
}
```

### T8.3 — `<NotificationDetail>` component

~60 LOC. Renders full notification content. CTA buttons (jump to expense, dismiss, etc.).

### T8.4 — `useNotifications` hook

~30 LOC. Fetches list. `markRead(id)` calls backend. Updates local state.

### T8.5 — Deep-link preservation

`/notifications/[id]` → redirect to `/notifications?open=[id]` (similar to P6 member edit).

`NotificationsPage` reads `?open=` query param → sets `selectedId` on mount.

### T8.6 — Stagger reveal on list

Wrap `<ul>` in `<StaggerReveal selector=":scope > li">` so notifications slide in sequentially on first paint.

### T8.7 — Tests

`NotificationsPage.test.tsx`: list render + click → slide-over opens. `useNotifications.test.tsx`: markRead updates state.

---

## Verification

- [ ] Detail route deleted
- [ ] `wc -l notifications/page.tsx` ≤ 100
- [ ] Click notification → slide-over slides in from right
- [ ] Old detail URL still works via redirect
- [ ] List staggers in on first paint (visible sequential reveal)
- [ ] Empty state for zero notifications
- [ ] `bun test` + lint pass

## Done when

Notifications is one page with master-detail slide-over. List reveals smoothly.

Phases 9-11 (agent harness, cache, empty states) finalize remaining concerns.
