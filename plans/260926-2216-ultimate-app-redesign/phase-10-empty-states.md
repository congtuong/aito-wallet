# Phase 10 — Empty States with Dual CTA

**Goal**: All list views show meaningful empty states with 2 CTAs.

**Files touched**: ~10. Net LOC +60.

**Reference**: research-260926-2216 §Pattern 10 (empty state with dual CTA).

---

## Tasks

### T10.1 — Create `<EmptyState>` primitive

`frontend/components/ui/empty-state.tsx`:

```tsx
"use client";
import Link from "next/link";
import type { LucideIcon } from "lucide-react";
import { Button } from "@/components/ui/button";

interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  description?: string;
  primaryAction?: { label: string; href?: string; onClick?: () => void };
  secondaryAction?: { label: string; href?: string; onClick?: () => void };
}

export function EmptyState({ icon: Icon, title, description, primaryAction, secondaryAction }: EmptyStateProps) {
  return (
    <div className="rounded-lg border bg-card p-8 text-center">
      <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-md bg-muted">
        <Icon className="h-5 w-5 text-muted-foreground" />
      </div>
      <p className="text-sm font-medium">{title}</p>
      {description && <p className="mt-1 text-xs text-muted-foreground">{description}</p>}
      {(primaryAction || secondaryAction) && (
        <div className="mt-4 flex justify-center gap-2">
          {primaryAction && (
            <Button size="sm" onClick={primaryAction.onClick} asChild={!!primaryAction.href}>
              {primaryAction.href ? <Link href={primaryAction.href}>{primaryAction.label}</Link> : primaryAction.label}
            </Button>
          )}
          {secondaryAction && (
            <Button size="sm" variant="outline" onClick={secondaryAction.onClick} asChild={!!secondaryAction.href}>
              {secondaryAction.href ? <Link href={secondaryAction.href}>{secondaryAction.label}</Link> : secondaryAction.label}
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
```

### T10.2 — Audit empty states across pages

```bash
grep -rn "No expenses yet\|empty\|placeholder\|chưa có\|No data" frontend/app/ frontend/components/
```

Find every empty state. Replace with `<EmptyState>`.

### T10.3 — Apply to dashboard

```tsx
{recentCashOuts.length === 0 && (
  <EmptyState
    icon={Receipt}
    title="Chưa có chi tiêu nào"
    description="Ghi lại khoản đầu tiên hoặc mời bạn bè"
    primaryAction={{ label: "Ghi chi tiêu", onClick: () => openQuickAction("expense") }}
    secondaryAction={{ label: "Mời thành viên", onClick: () => openInviteSheet() }}
  />
)}
```

### T10.4 — Apply to members page

```tsx
{members.length === 0 && (
  <EmptyState
    icon={Users}
    title="Chưa có thành viên"
    description="Mời bạn bè vào nhóm hoặc tạo thành viên ảo"
    primaryAction={{ label: "Mời", onClick: () => openInviteSheet() }}
    secondaryAction={{ label: "Tạo thành viên", href: `/t/${tenantId}/members/new` }}
  />
)}
```

### T10.5 — Apply to finance tabs

Each tab (Expenses, Transfers, Recurring) gets its own EmptyState with tab-appropriate CTA.

### T10.6 — Apply to notifications, recurring, settlement history

Audit + replace per-page.

### T10.7 — Add i18n strings

Add new keys to `lib/i18n/locales/vi/common.ts` and `en/common.ts`:

```typescript
// vi
empty: {
  expenses: { title: "Chưa có chi tiêu", description: "Ghi lại khoản đầu tiên hoặc mời bạn bè" },
  members: { title: "Chưa có thành viên", description: "..." },
  transfers: { title: "Chưa có chuyển tiền", description: "..." },
  recurring: { title: "Chưa có khoản định kỳ", description: "..." },
},
```

---

## Verification

- [ ] `bun test` passes
- [ ] All list views render EmptyState when empty
- [ ] Empty states have 2 CTAs each
- [ ] i18n keys exist in both en and vi

## Done when

Empty state is a first-class pattern, not afterthought. Users always see "next action" even on blank screens.

Phase 11 (verification) ties everything together.
