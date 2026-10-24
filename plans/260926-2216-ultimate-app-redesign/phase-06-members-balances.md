# Phase 6 — Members + Balances (bidirectional bars + suggested payments)

**Goal**: Replace `members/page.tsx` (565 LOC) with bidirectional balance bars + compact member list.

**Files touched**: ~5. Members: 565 → ~200 LOC. 1 new feature (suggested payments).

**Reference**: research-260926-2216 §Pattern 3 (bidirectional balance bar chart).

---

## Tasks

### T6.1 — Audit existing `DebtGraph` component

```bash
wc -l frontend/components/DebtGraph.tsx
cat frontend/components/DebtGraph.tsx
```

If it's already a graph (96 LOC), keep. If it's a list, replace.

### T6.2 — Extend `useFinanceData()` for balances

Add to hook:
- `debtPairs`: array of `{ from, to, amount }`
- `suggestedPayments`: array of `{ from, to, amount }` (reimbursement algorithm)

Backend already has debt summary at `/reports/debt-summary` (per `reportApi.debtSummary`). Wire that.

### T6.3 — Build `<BalanceBars>` component

`frontend/components/finance/BalanceBars.tsx`:

```tsx
"use client";
import { formatVnd } from "@/lib/api";

interface MemberBalance {
  id: string;
  name: string;
  netPosition: number;     // positive = others owe, negative = owes others
}

export function BalanceBars({ balances }: { balances: MemberBalance[] }) {
  const max = Math.max(...balances.map((b) => Math.abs(b.netPosition)), 1);
  return (
    <div className="rounded-lg border bg-card p-3 space-y-1.5">
      {balances.map((b) => {
        const pct = (Math.abs(b.netPosition) / max) * 50; // half-width
        const positive = b.netPosition >= 0;
        return (
          <div key={b.id} className="grid grid-cols-[80px_1fr_80px] items-center gap-2 text-xs">
            <span className="truncate text-right">{b.name}</span>
            <div className="relative h-3 bg-muted rounded-sm">
              <div className="absolute left-1/2 top-0 bottom-0 w-px bg-border" />
              {positive ? (
                <div className="absolute right-1/2 top-0 bottom-0 bg-emerald-500 rounded-l-sm" style={{ width: `${pct}%` }} />
              ) : (
                <div className="absolute left-1/2 top-0 bottom-0 bg-destructive rounded-r-sm" style={{ width: `${pct}%` }} />
              )}
            </div>
            <span className={`tabular-nums ${positive ? "text-emerald-600" : "text-destructive"}`}>
              {positive ? "+" : "−"}{formatVnd(Math.abs(b.netPosition))}
            </span>
          </div>
        );
      })}
    </div>
  );
}
```

### T6.4 — Build `<SuggestedPayments>` component

`frontend/components/finance/SuggestedPayments.tsx`:

```tsx
"use client";
import Link from "next/link";
import { formatVnd } from "@/lib/api";

interface Payment {
  fromId: string;
  fromName: string;
  toId: string;
  toName: string;
  amount: number;
}

export function SuggestedPayments({ payments, onSettle }: { payments: Payment[]; onSettle: (p: Payment) => void }) {
  if (payments.length === 0) {
    return (
      <div className="rounded-lg border bg-card p-6 text-center text-sm text-muted-foreground">
        Tất cả đã cân bằng 🎉
      </div>
    );
  }
  return (
    <div className="rounded-lg border bg-card divide-y">
      <p className="px-3 py-2 text-xs uppercase tracking-wider text-muted-foreground border-b">Đề xuất ({payments.length})</p>
      {payments.map((p, i) => (
        <div key={i} className="flex items-center justify-between px-3 py-2 text-sm">
          <div>
            <span className="font-medium">{p.fromName}</span>
            <span className="mx-1 text-muted-foreground">→</span>
            <span className="font-medium">{p.toName}</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="tabular-nums">{formatVnd(p.amount)}</span>
            <Button size="sm" variant="outline" onClick={() => onSettle(p)}>QR</Button>
          </div>
        </div>
      ))}
    </div>
  );
}
```

### T6.5 — Build `<MembersList>` compact component

`frontend/components/members/MembersList.tsx`:

```tsx
"use client";
import Link from "next/link";
import { Avatar } from "@/lib/ui/avatar";
import { Badge } from "@/lib/ui/badge";
import { formatVnd } from "@/lib/api";
import { cn } from "@/lib/helpers/utils";
import type { MemberResponse } from "@/lib/types";

interface Props {
  members: MemberResponse[];
  selfId?: string;
}

export function MembersList({ members, selfId }: Props) {
  return (
    <div className="rounded-lg border bg-card divide-y">
      {members.map((m) => {
        const balance = (m.credit ?? 0) - (m.remaining_debt ?? 0);
        const positive = balance >= 0;
        return (
          <Link
            key={m.id}
            href={`/t/${m.tenant_id}/members/${m.id}/edit`}
            className="flex items-center gap-3 px-3 py-2 hover:bg-muted/30 text-sm"
          >
            <Avatar name={m.display_name} src={m.avatar_url} className="h-8 w-8" />
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2">
                <span className="truncate font-medium">{m.display_name}</span>
                {m.user_id === null && <Badge variant="outline" className="text-[10px]">khách</Badge>}
                {m.role !== "member" && <Badge variant="secondary" className="text-[10px]">{m.role}</Badge>}
              </div>
            </div>
            <div className="flex items-center gap-2 tabular-nums shrink-0">
              <span className={positive ? "text-emerald-600" : "text-destructive"}>
                {positive ? "+" : "−"}{formatVnd(Math.abs(balance))}
              </span>
              {m.user_id === selfId && <span className="text-xs text-muted-foreground">(bạn)</span>}
            </div>
          </Link>
        );
      })}
    </div>
  );
}
```

### T6.6 — Refactor `members/page.tsx`

```tsx
"use client";
import { useTenantDashboardData } from "@/lib/hooks/use-tenant-dashboard-data";
import { BalanceBars } from "@/components/finance/BalanceBars";
import { SuggestedPayments } from "@/components/finance/SuggestedPayments";
import { MembersList } from "@/components/members/MembersList";
// ...

export default function MembersPage({ params }: { params: Promise<{ tenantId: string }> }) {
  const { tenantId } = use(params);
  const { members, debtSummary, isLoading } = useTenantDashboardData(tenantId);

  if (isLoading) return <MembersSkeleton />;

  const balances = members.map((m) => ({
    id: m.id, name: m.display_name,
    netPosition: (m.credit ?? 0) - (m.remaining_debt ?? 0),
  })).sort((a, b) => b.netPosition - a.netPosition);

  const suggested = computeSuggestedPayments(balances); // local greedy algorithm

  return (
    <div className="space-y-4">
      <header className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Thành viên ({members.length})</h1>
        <Button size="sm"><Plus /> Thêm</Button>
      </header>
      <BalanceBars balances={balances} />
      <SuggestedPayments payments={suggested} onSettle={(p) => openSettleDialog(p)} />
      <MembersList members={members} selfId={user?.id} />
    </div>
  );
}
```

### T6.7 — Implement `computeSuggestedPayments()` greedy algorithm

`frontend/lib/helpers/settlement-transfers.ts` (already exists per file listing). Extend with greedy match-largest-debtor-to-largest-creditor:

```typescript
export function computeSuggestedPayments(balances: MemberBalance[]): Payment[] {
  const debtors = balances.filter((b) => b.netPosition < 0).map((b) => ({ ...b, remaining: -b.netPosition })).sort((a, b) => b.remaining - a.remaining);
  const creditors = balances.filter((b) => b.netPosition > 0).map((b) => ({ ...b, remaining: b.netPosition })).sort((a, b) => b.remaining - a.remaining);
  const payments: Payment[] = [];
  let i = 0, j = 0;
  while (i < debtors.length && j < creditors.length) {
    const pay = Math.min(debtors[i].remaining, creditors[j].remaining);
    payments.push({ fromId: debtors[i].id, fromName: debtors[i].name, toId: creditors[j].id, toName: creditors[j].name, amount: pay });
    debtors[i].remaining -= pay;
    creditors[j].remaining -= pay;
    if (debtors[i].remaining === 0) i++;
    if (creditors[j].remaining === 0) j++;
  }
  return payments;
}
```

---

## Verification

- [ ] `bun test` passes
- [ ] `wc -l frontend/app/(app)/t/[tenantId]/members/page.tsx` ≤220
- [ ] Balance bars render with correct sign coloring
- [ ] Suggested payments reduce total transaction count (greedy algorithm)
- [ ] Manual flow: open members page → see balance overview → click QR → settle dialog opens
- [ ] G1 partial: user identifies who-owes-whom in <10s

## Done when

Members page reads as 3 blocks (bars, suggested, list). Greedy algorithm minimizes transactions. Settlement CTA one tap.

Phase 7 (agent harness) switches focus to backend.
