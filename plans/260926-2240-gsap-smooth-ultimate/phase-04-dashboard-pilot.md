# Phase 4 — Dashboard with Stagger Reveal + Number Tickers

**Goal**: Compress dashboard from 447→~200 LOC. Hero balance animates. Cards stagger in. Smoothest first impression.

**Skills invoked**:
- `ak-frontend-design` (`motion-craft.md` §1 stagger rule: 30-60ms per item, ≤500ms total)
- `ak-ui-ux-pro-max` (`data/ux-guidelines.csv` for dashboard interaction patterns, hero pattern)

**Files touched**: ~4. Dashboard file shrinks. 3-up actions + hero balance + pending list.

---

## Tasks

### T4.1 — Dashboard layout

`frontend/app/(app)/t/[tenantId]/dashboard/page.tsx` → `~200 LOC`:

```tsx
"use client";
import { useTenantDashboardData } from "@/lib/hooks/use-tenant-dashboard-data";
import { StaggerReveal } from "@/components/motion/StaggerReveal";
import { NumberTicker } from "@/components/motion/NumberTicker";

export default function DashboardPage() {
  const data = useTenantDashboardData();
  if (data.isLoading) return <DashboardSkeleton />;

  const debt = data.debtSummary?.yourBalance ?? 0;
  const isOwed = debt > 0;

  return (
    <div className="space-y-6 px-4 py-6">
      {/* Hero balance with animated ticker */}
      <HeroBalance debt={debt} isOwed={isOwed} tenant={data.tenant} />

      {/* 3-up quick actions */}
      <StaggerReveal stagger={0.08} selector=":scope > a">
        <div className="grid grid-cols-3 gap-3">
          <QuickAction href="cash-out/new" icon={PlusIcon} label={t("action.newExpense")} />
          <QuickAction href="transfers/new" icon={ArrowLeftRight} label={t("action.transfer")} />
          <QuickAction href="members" icon={UserPlus} label={t("action.invite")} />
        </div>
      </StaggerReveal>

      {/* Pending transfers */}
      <Card title={t("dashboard.pending")}>
        {data.pendingTransfers.length === 0
          ? <EmptyState cta={t("action.newExpense")} href="cash-out/new" />
          : <PendingList items={data.pendingTransfers} />
        }
      </Card>

      {/* Recent activity */}
      <Card title={t("dashboard.recent")}>
        <RecentList items={data.recentCashOuts} />
      </Card>

      {/* Chart */}
      <Card title={t("dashboard.trend")}>
        <TrendChart data={data.chartCashOuts} />
      </Card>
    </div>
  );
}
```

### T4.2 — `<HeroBalance>` component

`frontend/components/dashboard/HeroBalance.tsx`:

```tsx
"use client";
import { NumberTicker } from "@/components/motion/NumberTicker";
import { formatVnd } from "@/lib/helpers/format";

export function HeroBalance({ debt, isOwed, tenant }: { debt: number; isOwed: boolean; tenant: { name: string } }) {
  return (
    <div className="text-center py-6">
      <div className="text-xs uppercase text-muted-foreground tracking-wider mb-1">{tenant.name}</div>
      <div className={`text-5xl font-bold tabular-nums ${isOwed ? "text-emerald-600" : debt < 0 ? "text-rose-600" : "text-foreground"}`}>
        <NumberTicker value={Math.abs(debt)} format={formatVnd} duration={0.6} />
      </div>
      <div className="text-sm text-muted-foreground mt-2">{isOwed ? t("dashboard.owedToYou") : t("dashboard.youOwe")}</div>
    </div>
  );
}
```

### T4.3 — `<QuickAction>` and `<DashboardSkeleton>`

Both small components (~30 LOC each). Build.

### T4.4 — Use hook from P2

Dashboard no longer wraps its own `Promise.allSettled` (50+ lines moved to `useTenantDashboardData`). Single call.

### T4.5 — Audit existing GSAP

If `dashboard/page.tsx` had GSAP usage, ensure it respects `useRef` first-mount gating. Remove if redundant with `<StaggerReveal>`.

### T4.6 — Wire up NumberTicker with smooth number animation

Test that on data refresh, balance changes smoothly animate to new value (not jump).

### T4.7 — Tests

`dashboard/page.test.tsx`: renders hero + 3 actions + pending list with mock data.

---

## Verification

- [ ] `wc -l dashboard/page.tsx` ≤ 200
- [ ] Page loads, hero animates from 0 (or last value) to balance
- [ ] Cards stagger in on mount (visible delay between them)
- [ ] QuickAction buttons navigate to correct routes
- [ ] Pending list empty state uses `<EmptyState>` (P11)
- [ ] No `Promise.allSettled` in dashboard file
- [ ] `bun test` + `bun run lint` pass

## Done when

Dashboard is compact, smooth, fast. Hero balance animates. Cards stagger in.

Phase 5 (finance) extends this pattern.
