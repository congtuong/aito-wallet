# Phase 2 — Frontend Dedupe (hooks, nav-config)

**Goal**: Single source of truth for nav. Extract tenant + dashboard data hooks.

**Skills invoked**:
- `ak-frontend-development` (React/TS patterns, Next.js App Router)
- `ak-react-best-practices` (`rules/client-swr-dedup.md` for data fetching, `rules/bundle-dynamic-imports.md` for code splitting)

**Files touched**: ~8. Net LOC −300.

**Difference from previous plan**: drop Copilot consolidation task (GSAP morph in P1 handles the surface unification differently).

---

## Tasks

### T2.1 — Create `lib/nav-config.ts`

```typescript
import { LayoutDashboard, Wallet, Users, Settings, HelpCircle, type LucideIcon } from "lucide-react";

export interface NavItem { href: string; labelKey: string; icon: LucideIcon; }

export const tenantNavItems = (tenantId: string, t: (k: string) => string): NavItem[] => [
  { href: `/t/${tenantId}/dashboard`, labelKey: "common.dashboard", icon: LayoutDashboard },
  { href: `/t/${tenantId}/finance`, labelKey: "common.finance", icon: Wallet },
  { href: `/t/${tenantId}/members`, labelKey: "common.community", icon: Users },
  { href: `/t/${tenantId}/settings`, labelKey: "common.settings", icon: Settings },
];

export const globalNavItems = (t: (k: string) => string): NavItem[] => [
  { href: "/guide", labelKey: "common.userGuide", icon: HelpCircle },
];
```

### T2.2 — Refactor `AppSidebar.tsx`

Replace nav array (lines 66-76) with import from `lib/nav-config`.

### T2.3 — Refactor `(app)/layout.tsx`

Replace nav array (lines 183-209) and mobile dropdown nav (lines 226-345) with same import.

### T2.4 — Extract `useCurrentTenant()` hook

`frontend/lib/hooks/use-current-tenant.ts` — consolidate regex + useRef flag + storage sync. Used by layout.

### T2.5 — Extract `useTenantDashboardData()` hook

`frontend/lib/hooks/use-tenant-dashboard-data.ts` — wraps 9-call `Promise.allSettled` from `dashboard/page.tsx`. Used by dashboard (P4) and finance (P5) and members (P6).

Returns:
```typescript
{
  tenant, members, recentCashOuts, chartCashOuts, pendingTransfers, allTransfers,
  reportSummary, debtSummary, upcomingRecurring, isLoading, refresh
}
```

### T2.6 — Wrap layout with `<PageTransition>`

Replace `<main>{children}</main>` with `<PageTransition>` (from P1).

---

## Verification

- [ ] `bun test` passes
- [ ] `bun run lint` passes
- [ ] `wc -l layout.tsx` ≤250
- [ ] Sidebar + mobile menu show same labels from same source
- [ ] Page transition animation works on every route change

## Done when

Nav has one source. Tenant + dashboard hooks reusable. Routes animate via PageTransition.

Phase 3 (form consolidation) builds on this.
