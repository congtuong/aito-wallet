# Phase 5 — Finance Page (3-tab group detail + temporal grouping)

**Goal**: Convert `finance/page.tsx` (942 LOC) to 3-tab in-page layout with temporal grouping.

**Files touched**: ~8. Finance: 942 → ~300 LOC. New components.

**Reference**: research-260926-2216 §Pattern 1 (3-tab group detail), §Pattern 2 (temporal grouping).

---

## Tasks

### T5.1 — Audit current finance page

```bash
grep -n "useState\|useEffect\|fetch\|api" frontend/app/(app)/t/[tenantId]/finance/page.tsx | head -50
```

Identify the 3 logical sections:
- Expenses (current: list + filter + create)
- Transfers (current: separate route or sub-tab)
- Recurring (current: separate route)

### T5.2 — Create 3-tab layout component

`frontend/components/finance/FinanceTabs.tsx`:

```tsx
"use client";
import { useState } from "react";
import { cn } from "@/lib/helpers/utils";

interface Tab {
  id: string;
  label: string;
  badge?: number;
}

interface FinanceTabsProps {
  tabs: Tab[];
  defaultTab?: string;
  children: (active: string) => React.ReactNode;
}

export function FinanceTabs({ tabs, defaultTab, children }: FinanceTabsProps) {
  const [active, setActive] = useState(defaultTab ?? tabs[0]?.id);
  return (
    <div>
      <div className="flex border-b">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActive(tab.id)}
            className={cn(
              "px-4 py-2 text-sm border-b-2 -mb-px",
              active === tab.id ? "border-primary text-foreground font-medium" : "border-transparent text-muted-foreground",
            )}
          >
            {tab.label}
            {tab.badge !== undefined && tab.badge > 0 && (
              <span className="ml-2 inline-flex h-5 min-w-[20px] items-center justify-center rounded-full bg-muted px-1.5 text-[10px]">{tab.badge}</span>
            )}
          </button>
        ))}
      </div>
      <div className="pt-4">{children(active)}</div>
    </div>
  );
}
```

### T5.3 — Extract `useFinanceData()` hook

Create `frontend/lib/hooks/use-finance-data.ts` covering the 4-5 API calls currently in finance/page.tsx.

Returns:
```typescript
{
  cashOuts: CashOutResponse[];
  transfers: TransferResponse[];
  recurring: RecurringCashOutResponse[];
  isLoading: boolean;
  refresh: () => void;
}
```

### T5.4 — Build `<ExpensesTab>` with temporal grouping

`frontend/components/finance/ExpensesTab.tsx`:

```tsx
"use client";
import { formatVnd } from "@/lib/api";
import type { CashOutResponse } from "@/lib/types";

const groupByDate = (items: CashOutResponse[]): { label: string; items: CashOutResponse[] }[] => {
  const fmt = new Intl.RelativeTimeFormat("vi", { numeric: "auto" });
  // ... group by "Tuần này" / "Tuần trước" / "Tháng trước" / "Mùa này"
};

export function ExpensesTab({ items, onRowClick }: { items: CashOutResponse[]; onRowClick: (id: string) => void }) {
  const groups = groupByDate(items);
  return (
    <div className="space-y-4">
      {groups.map((g) => (
        <section key={g.label}>
          <h3 className="text-xs uppercase tracking-wider text-muted-foreground mb-1">{g.label}</h3>
          <ul className="rounded-lg border bg-card divide-y">
            {g.items.map((co) => (
              <li key={co.id} onClick={() => onRowClick(co.id)} className="flex items-center justify-between px-3 py-2 cursor-pointer hover:bg-muted/30">
                <div className="min-w-0 truncate">{co.title}</div>
                <div className="tabular-nums text-sm">−{formatVnd(co.total_amount)}</div>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
```

### T5.5 — Build `<TransfersTab>` (reuse PendingList from P4)

Render pending and settled transfers in two sections.

### T5.6 — Build `<RecurringTab>`

Keep existing pattern, simplify with shared StatStrip from P4.

### T5.7 — Wire tabs in `finance/page.tsx`

Replace 942 LOC with:

```tsx
"use client";
import { useTenantDashboardData } from "@/lib/hooks/use-tenant-dashboard-data"; // extended
import { FinanceTabs } from "@/components/finance/FinanceTabs";
import { ExpensesTab } from "@/components/finance/ExpensesTab";
// ...

export default function FinancePage({ params }: { params: Promise<{ tenantId: string }> }) {
  const { tenantId } = use(params);
  const data = useFinanceData(tenantId);

  return (
    <div className="space-y-4">
      <header className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Tài chính</h1>
        <Button size="sm"><Plus /> Ghi</Button>
      </header>
      <FinanceTabs
        tabs={[
          { id: "expenses", label: "Chi tiêu", badge: data.cashOuts.length },
          { id: "transfers", label: "Chuyển tiền", badge: data.transfers.filter(t => t.status !== "settled").length },
          { id: "recurring", label: "Định kỳ" },
        ]}
      >
        {(active) => {
          if (active === "expenses") return <ExpensesTab items={data.cashOuts} onRowClick={...} />;
          if (active === "transfers") return <TransfersTab items={data.transfers} />;
          return <RecurringTab items={data.recurring} />;
        }}
      </FinanceTabs>
    </div>
  );
}
```

---

## Verification

- [ ] `bun test` passes
- [ ] `wc -l frontend/app/(app)/t/[tenantId]/finance/page.tsx` ≤300
- [ ] Manual smoke: switch tabs preserves scroll, temporal groups render, search works
- [ ] Existing tests pass (`FinancePage.test.tsx`)
- [ ] Lighthouse: TTI <2s on finance page

## Done when

Finance page reads as a single page with 3 tabs. No route navigation between Expenses/Transfers/Recurring.

Phase 6 (members + balances) extends the same pattern.
