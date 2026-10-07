# Phase 5 — Finance: Single page, 3 tabs, GSAP slide-fade

**Goal**: Extract Expenses/Transfers/Recurring views from `finance/page.tsx` (942 LOC single file) → internal 3 tabs with TabTransition. LOC: 942→~250. **No route deletes** — the file does not have sub-routes (per validation decision 2).

**Skills invoked**:
- `ak-frontend-design` (`motion-craft.md` §1, §2 for tab transition timing)
- `ak-react-best-practices` (`rules/rendering-activity.md` — `<Activity>` keeps each tab's DOM mounted across switches, preserves scroll/focus state)
- `ak-frontend-development` (component extraction, FAB patterns)

**Files touched**: ~5. 1 page file shrunk, 3 view components added.

---

## Tasks

### T5.1 — Read `finance/page.tsx` and identify 3 sections

```bash
wc -l frontend/app/\(app\)/t/\[tenantId\]/finance/page.tsx   # 942 expected
```

Read the file. Identify Expenses / Transfers / Recurring sections (likely marked with comments or distinct JSX blocks).

### T5.2 — Define tab navigation

`frontend/components/finance/FinanceTabs.tsx`:

```tsx
"use client";
import { useState } from "react";
import { TabTransition } from "@/components/motion/TabTransition";
import { ExpensesView } from "./ExpensesView";
import { TransfersView } from "./TransfersView";
import { RecurringView } from "./RecurringView";

type TabKey = "expenses" | "transfers" | "recurring";
const ORDER: TabKey[] = ["expenses", "transfers", "recurring"];

export function FinanceTabs() {
  const [active, setActive] = useState<TabKey>("expenses");
  const prev = useRef<TabKey>("expenses");
  const direction = ORDER.indexOf(active) >= ORDER.indexOf(prev.current) ? "forward" : "back";
  useEffect(() => { prev.current = active; }, [active]);

  return (
    <div className="space-y-4">
      <div className="flex gap-1 border-b">
        {ORDER.map((key) => (
          <button
            key={key}
            onClick={() => setActive(key)}
            className={`px-4 py-2 text-sm font-medium transition-colors ${active === key ? "border-b-2 border-primary text-foreground" : "text-muted-foreground hover:text-foreground"}`}
          >
            {t(`finance.tabs.${key}`)}
          </button>
        ))}
      </div>

      <TabTransition tabKey={active} direction={direction}>
        {active === "expenses" && <ExpensesView />}
        {active === "transfers" && <TransfersView />}
        {active === "recurring" && <RecurringView />}
      </TabTransition>
    </div>
  );
}
```

### T5.3 — Extract 3 views from existing route files

Each view: `ExpensesView` / `TransfersView` / `RecurringView`. Move from deleted route files. Use `useTenantDashboardData` hook from P2 for shared data.

### T5.4 — Slim main `/finance/page.tsx`

```tsx
import { FinanceTabs } from "@/components/finance/FinanceTabs";

export default function FinancePage() {
  return <FinanceTabs />;
}
```

### T5.5 — Add "+ New" FAB at /finance level

Floating action button bottom-right. Opens `<SlideOver>` with `<RecordExpenseForm>` (uses `AmountInput`, `MemberPicker` from P3).

### T5.6 — Form components

`RecordExpenseForm`, `RecordTransferForm`, `RecordRecurringForm` each ~80 LOC. Use P3 primitives.

### T5.7 — Tests

`FinanceTabs.test.tsx`: clicking tab swaps view. `RecordExpenseForm.test.tsx`: integer VND input + member selection + submit.

---

## Verification

- [ ] 3 sub-route files deleted
- [ ] `wc -l finance/page.tsx` ≤ 60
- [ ] Combined view LOC ≤ 250
- [ ] Tab click → GSAP slide-fade (visible direction: forward on right-tab, back on left)
- [ ] Each tab's data loads correctly
- [ ] `+` FAB opens slide-over with appropriate form
- [ ] `bun test` + `bun run lint` pass
- [ ] Old URLs (`/finance/expenses/123`) — redirect to `/finance#expenses` + auto-select tab via `?tab=` search param

## Done when

Finance is one page. 3 tabs slide between sections smoothly. All forms use P3 primitives.

Phase 6 (members+balances) applies same pattern.
