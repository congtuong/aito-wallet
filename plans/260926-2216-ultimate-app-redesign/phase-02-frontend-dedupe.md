# Phase 2 — Frontend Dedupe (hooks, nav config, copilot consolidation)

**Goal**: Kill the 3-way nav duplication. Extract tenant + dashboard data hooks. Consolidate copilot surfaces.

**Files touched**: ~10. Net LOC −300.

**Reference**: brainstorm-260926-2156 §Investigation findings, frontend.

---

## Tasks

### T2.1 — Create `lib/nav-config.ts`

```typescript
// frontend/lib/nav-config.ts
import {
  LayoutDashboard, Wallet, Users, Settings, HelpCircle,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  href: string;
  labelKey: string;
  icon: LucideIcon;
}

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

Replace lines 66-76 (nav items array) with:

```typescript
import { tenantNavItems, globalNavItems } from "@/lib/nav-config";
// ...
const navItems = [...tenantNavItems(tenantId!, t), ...globalNavItems(t)];
```

### T2.3 — Refactor `(app)/layout.tsx`

Replace lines 183-209 (duplicated nav items) with same import. Same data source.

### T2.4 — Refactor mobile dropdown

Layout.tsx lines 226-345 contain mobile menu rendering navItems map. Use same `tenantNavItems(tenantId, t)`.

### T2.5 — Extract `useCurrentTenant()` hook

Create `frontend/lib/hooks/use-current-tenant.ts`:

```typescript
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { tenantApi } from "@/lib/api";
import type { TenantResponse } from "@/lib/types";
import { getLastTenantId, saveLastTenantId } from "@/lib/context/storage";

export function useCurrentTenant(tenants: TenantResponse[], hasLoadedTenants: boolean) {
  const pathname = usePathname();
  const tenantIdMatch = pathname.match(/^\/t\/([^/]+)/);
  const urlTenantId = tenantIdMatch ? tenantIdMatch[1] : undefined;

  const [storedTenantId, setStoredTenantId] = useState<string | undefined>(
    () => (typeof window !== "undefined" ? getLastTenantId() || undefined : undefined),
  );

  if (urlTenantId && urlTenantId !== storedTenantId) {
    setStoredTenantId(urlTenantId);
  }

  useEffect(() => {
    if (urlTenantId) saveLastTenantId(urlTenantId);
  }, [urlTenantId]);

  const requestedTenantId = urlTenantId || storedTenantId;
  const currentTenant = tenants.find((t) => t.id === requestedTenantId);
  const isWaitingForTenant = !!urlTenantId && !hasLoadedTenants;

  return {
    urlTenantId,
    requestedTenantId,
    currentTenant,
    tenantId: currentTenant?.id,
    isWaitingForTenant,
  };
}
```

Replace the entire block at `layout.tsx:90-161` with `const { tenantId, currentTenant, isWaitingForTenant } = useCurrentTenant(tenants, hasLoadedTenants);`.

### T2.6 — Extract `useTenantDashboardData()` hook

Create `frontend/lib/hooks/use-tenant-dashboard-data.ts` containing the 9-call `Promise.allSettled` block from `dashboard/page.tsx:87-155`.

Return shape:

```typescript
interface DashboardData {
  tenant: TenantResponse | null;
  members: MemberResponse[];
  recentCashOuts: CashOutResponse[];
  chartCashOuts: CashOutResponse[];
  pendingTransfers: TransferResponse[];
  allTransfers: TransferResponse[];
  reportSummary: ReportSummary | null;
  debtSummary: DebtSummaryResponse | null;
  upcomingRecurring: RecurringCashOutResponse[];
  isLoading: boolean;
  refresh: () => void;
}
```

`dashboard/page.tsx` shrinks from 447 → ~200 LOC.

### T2.7 — Consolidate Copilot surfaces

Audit which is canonical:
- `CopilotChat` (used in `chat/page.tsx`)
- `CopilotSidePanel` (used in `(app)/layout.tsx` shell)
- `DynamicIslandCopilot` (also in layout)
- `CopilotKitBoundary`, `CopilotKitWithAuth`, `CopilotSessionManager` (wrappers)

**Decision rule**: CopilotSidePanel = primary surface for all routes. Drop `DynamicIslandCopilot` and `CopilotChat` from `(app)/layout.tsx`. Keep `CopilotChat` for `/chat` page only.

Update `lib/copilot/copilot-panel.ts` (the `shouldShowCopilotPanel` function) to keep one surface per route.

---

## Verification

- [ ] `bun test` passes
- [ ] `bun run lint` passes
- [ ] `wc -l frontend/app/(app)/layout.tsx` ≤250 (was 375)
- [ ] `wc -l frontend/components/AppSidebar.tsx` ≤260 (was 306)
- [ ] `wc -l frontend/app/(app)/t/[tenantId]/dashboard/page.tsx` ≤220 (will hit 200 in P4)
- [ ] Manual smoke: navigate dashboard → finance → members → settings → guide → back. Sidebar + mobile menu show same labels.
- [ ] No "Copilot" component rendered twice on any route

## Done when

Nav data has single source. Tenant resolution is one hook. Dashboard data fetching is one hook. Copilot shows once per route.

Phase 3 (form consolidation) builds on this.
