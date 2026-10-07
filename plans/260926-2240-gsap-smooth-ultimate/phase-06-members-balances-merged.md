# Phase 6 — Members + Balances: View switcher + edit slide-over

**Goal**: Merge `/members` + `/members/[id]/edit` + balance bars → single page with TabTransition (list ↔ bars) and SlideOver for edit. LOC: 565→~280. Also delete orphan `members/new/` directory (per validation decision 5).

**Skills invoked**:
- `ak-frontend-design` (`motion-craft.md` §1 layout-change duration for SlideOver)
- `ak-react-best-practices` (`rules/rendering-activity.md` — `<Activity>` wraps SlideOver so edit form state preserved when toggled)
- `ak-frontend-development` (middleware for deep-link redirects)

**Files touched**: ~6. 2 route directories deleted (`members/[id]/edit/` + `members/new/`), 1 page reorganized.

---

## Tasks

### T6.1 — Delete orphan `members/new/`

```bash
git rm -r frontend/app/\(app\)/t/\[tenantId\]/members/new/
```

Verify no callers via `grep -rn "members/new" frontend/`.

---

## Tasks

### T6.1 — Delete edit route file

```bash
git rm frontend/app/\(app\)/t/\[tenantId\]/members/\[id\]/edit/page.tsx
```

Edit becomes a slide-over panel.

### T6.2 — Define view-switcher page

`frontend/app/(app)/t/[tenantId]/members/page.tsx`:

```tsx
"use client";
import { useState } from "react";
import { TabTransition } from "@/components/motion/TabTransition";
import { SlideOver } from "@/components/motion/SlideOver";
import { MembersListView } from "@/components/members/MembersListView";
import { MembersBalancesView } from "@/components/members/MembersBalancesView";
import { MemberEditForm } from "@/components/members/MemberEditForm";

type View = "list" | "balances";

export default function MembersPage() {
  const [view, setView] = useState<View>("list");
  const [editingId, setEditingId] = useState<string | null>(null);
  const direction = view === "balances" ? "forward" : "back";

  return (
    <div className="space-y-4 px-4 py-6">
      <div className="flex items-center justify-between">
        <h1 className="text-lg font-semibold">{t("community.members")}</h1>
        <div className="flex gap-1">
          <button onClick={() => setView("list")} className={view === "list" ? "tab-active" : "tab"}>{t("community.tabs.members")}</button>
          <button onClick={() => setView("balances")} className={view === "balances" ? "tab-active" : "tab"}>{t("community.tabs.balances")}</button>
        </div>
      </div>

      <TabTransition tabKey={view} direction={direction}>
        {view === "list"
          ? <MembersListView onEdit={(id) => setEditingId(id)} />
          : <MembersBalancesView onMemberClick={(id) => setEditingId(id)} />
        }
      </TabTransition>

      <SlideOver open={editingId !== null} onClose={() => setEditingId(null)} side="right">
        {editingId && <MemberEditForm memberId={editingId} onClose={() => setEditingId(null)} />}
      </SlideOver>
    </div>
  );
}
```

### T6.3 — `<MembersListView>` component

~70 LOC. Avatar grid, online indicator, role badge, edit-on-click. Uses `useTenantDashboardData().members`.

### T6.4 — `<MembersBalancesView>` component

~80 LOC. Bidirectional balance bars (from previous plan P6). Greedy settlement algorithm. Tap member → opens edit slide-over with that member's data.

### T6.5 — `<MemberEditForm>` component

~80 LOC. Edit name, avatar, role, leave group. Uses P3 primitives where applicable.

### T6.6 — Deep-link preservation

`/members/[id]/edit` redirects:
```typescript
// middleware.ts
if (path.match(/^\/t\/[^/]+\/members\/[^/]+\/edit$/)) {
  const [, , tenantId, , memberId] = path.split("/");
  return NextResponse.redirect(`${origin}/t/${tenantId}/members?edit=${memberId}`);
}
```

In `/members/page.tsx`, read `edit` query param → `setEditingId()` on mount.

### T6.7 — Tests

`MembersListView.test.tsx`: avatar grid + role badges. `MembersBalancesView.test.tsx`: greedy settlement matches prior output. SlideOver opens on edit click.

---

## Verification

- [ ] `/members/[id]/edit` route deleted
- [ ] Main page has view-switcher tabs + slide-over
- [ ] Tap member → slide-over slides in from right
- [ ] Close slide-over → slides out, list returns
- [ ] Switch list↔balances → slide-fade
- [ ] Old edit URL still works via redirect
- [ ] Greedy settlement outcome unchanged from old logic
- [ ] `bun test` + lint pass
- [ ] `wc -l members/page.tsx` ≤ 100

## Done when

Members + balances + edit are one page. View switcher + slide-over feel continuous.

Phase 7 (settings) follows same pattern.
