# Phase 4 — Dashboard Pilot (3-up actions + dense stats + pending list)

**Goal**: Rewrite `dashboard/page.tsx` using consolidated hooks (P2) and Linear-style density (P1). Pilot the "ultimate" dashboard.

**Files touched**: ~5. Dashboard: 447 → ~200 LOC.

**Reference**: research-260926-2216 §Pattern 1 (hero balance + 3-up quick action), §Pattern 4 (typography).

---

## Tasks

### T4.1 — Use `useTenantDashboardData()`

After P2, this hook returns all 9 data slices. Replace `dashboard/page.tsx:60-155` (manual useState + Promise.allSettled block) with:

```typescript
const { tenant, members, recentCashOuts, chartCashOuts, pendingTransfers,
        allTransfers, reportSummary, debtSummary, upcomingRecurring,
        isLoading, refresh } = useTenantDashboardData(tenantId);
```

### T4.2 — Replace hero block

Replace lines 207-232 (hero with greeting + share button) with Linear-style header:

```tsx
<div className="flex items-center justify-between gap-3 border-b pb-3">
  <div>
    <h1 className="text-2xl font-semibold tabular-nums">
      {tenant?.name ?? t("dashboard.titleFallback")}
    </h1>
    <p className="text-sm text-muted-foreground">{user?.name?.split(" ")[0]}</p>
  </div>
  <Button variant="ghost" size="sm" onClick={shareGroup}>
    <Share2 className="h-4 w-4" />
  </Button>
</div>
```

### T4.3 — Add hero balance card

New component `frontend/components/dashboard/HeroBalance.tsx`:

```tsx
"use client";
import { useLocale } from "@/lib/context/locale-context";
import { formatVnd } from "@/lib/api";

interface HeroBalanceProps {
  netPosition: number;        // credit - debt
  pendingCount: number;
  overdueCount: number;
}

export function HeroBalance({ netPosition, pendingCount, overdueCount }: HeroBalanceProps) {
  const { t } = useLocale();
  const isPositive = netPosition >= 0;

  return (
    <div className="rounded-lg border bg-card p-4">
      <p className="text-xs uppercase tracking-wider text-muted-foreground">
        {t("dashboard.heroBalance.label")}
      </p>
      <p className={`text-3xl font-semibold tabular-nums ${isPositive ? "text-emerald-600" : "text-destructive"}`}>
        {isPositive ? "+" : "−"}{formatVnd(Math.abs(netPosition))}
      </p>
      <p className="mt-1 text-xs text-muted-foreground">
        {isPositive
          ? t("dashboard.heroBalance.othersOwe", { count: pendingCount })
          : t("dashboard.heroBalance.youOwe", { count: pendingCount })}
      </p>
    </div>
  );
}
```

### T4.4 — Add 3-up quick actions

Replace lines 235-338 (5-button grid) with `<QuickActions variant="3-up">` (Phase 3 component or new):

```tsx
<QuickActions
  actions={[
    { id: "record", icon: PlusCircle, label: t("dashboard.actions.record"), primary: true, onClick: () => openQuickAction("expense") },
    { id: "settle", icon: Send, label: t("dashboard.actions.settle"), onClick: () => openQuickAction("transfer") },
    { id: "invite", icon: UserPlus, label: t("dashboard.actions.invite"), onClick: () => openQuickAction("member") },
  ]}
/>
```

`More` sheet for admin-only actions (topup, settings).

### T4.5 — Add pending settlements list

New component `frontend/components/dashboard/PendingList.tsx`:

```tsx
"use client";
import Link from "next/link";
import { formatVnd } from "@/lib/api";
import type { TransferResponse } from "@/lib/types";

interface PendingItem {
  id: string;
  title: string;
  amount: number;
  href: string;
  counterparty?: string;
}

export function PendingList({ title, items }: { title: string; items: PendingItem[] }) {
  return (
    <div className="rounded-lg border bg-card">
      <p className="px-3 py-2 text-xs uppercase tracking-wider text-muted-foreground border-b">{title}</p>
      {items.length === 0 ? (
        <p className="px-3 py-6 text-center text-sm text-muted-foreground">Không có mục nào</p>
      ) : (
        <ul className="divide-y">
          {items.map((it) => (
            <li key={it.id}>
              <Link href={it.href} className="flex items-center justify-between px-3 py-2 hover:bg-muted/30 text-sm">
                <div className="min-w-0 truncate">{it.title}</div>
                <div className="flex items-center gap-2 shrink-0 tabular-nums">
                  <span className="text-destructive">−{formatVnd(it.amount)}</span>
                  <ChevronRight className="h-3 w-3 text-muted-foreground" />
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
```

### T4.6 — Replace dense stat strip

Replace `ThisMonthStats` block (lines 341-346) + `DashboardCharts` (lines 349-353) with `<StatStrip>`:

```tsx
<StatStrip
  stats={[
    { label: t("dashboard.stats.spent"), value: formatVnd(reportSummary?.total_spent ?? 0) },
    { label: t("dashboard.stats.settled"), value: formatVnd(reportSummary?.total_settled ?? 0) },
    { label: t("dashboard.stats.net"), value: formatVnd(myNetPosition), tone: myNetPosition >= 0 ? "pos" : "neg" },
    { label: t("dashboard.stats.active"), value: String(members.length) },
  ]}
/>
```

### T4.7 — Keep GSAP but run only on first mount

Lines 167-190: GSAP timeline fires on every `isLoading` change. Wrong. GSAP = motion library for smooth UX, not re-animation on every data refresh. Fix:

```typescript
const hasAnimated = useRef(false);

useEffect(() => {
  if (isLoading || hasAnimated.current) return;
  hasAnimated.current = true;

  const ctx = gsap.context(() => {
    gsap.fromTo(".animate-header", { y: -20, opacity: 0 }, { y: 0, opacity: 1, duration: 0.6, ease: "power3.out" });
    gsap.fromTo(".animate-section", { y: 16, opacity: 0 }, { y: 0, opacity: 1, duration: 0.5, stagger: 0.08, ease: "power2.out", delay: 0.15 });
  }, containerRef);
  return () => ctx.revert();
}, [isLoading]);
```

`useRef` guard = animation runs once on first paint only. Subsequent data refreshes don't re-trigger.

Audit other GSAP usages (per Phase 1.5 audit): collapse/expand → migrate to CSS transition. Sequential list reveal → keep GSAP.

### T4.8 — Add skeleton loading

Replace `<Loader2>` spinner (lines 192-198) with `<DashboardSkeleton>` from P1's skeleton primitive.

---

## Verification

- [ ] `bun test` passes
- [ ] `wc -l frontend/app/(app)/t/[tenantId]/dashboard/page.tsx` ≤220
- [ ] Manual smoke: dashboard loads, hero number renders, 3 actions present, pending list works, stat strip aligned
- [ ] Lighthouse (manual): LCP <2s on local
- [ ] G1 partial: user can identify balance + next action in <5s

## Done when

Dashboard reads like Splid/Spliit: dense, single hero number, 3 actions, pending list, stat strip. No charts in hero.

Phase 5 (finance) reuses pending list pattern.
