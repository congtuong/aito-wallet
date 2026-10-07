# Phase 11 — Empty State primitive

**Goal**: Every empty list shows dual CTA + illustration. Apply across all main pages.

**Skills invoked**:
- `ak-frontend-design` (`motion-craft.md` §1 entrance timing for empty state reveal)
- `ak-ui-ux-pro-max` (`data/ux-guidelines.csv` — empty state interaction patterns, dual CTA guidance)

**Files touched**: ~5 + replace inline placeholders. Net LOC +60.

---

## Tasks

### T11.1 — `<EmptyState>` primitive

`frontend/components/ui/empty-state.tsx`:

```tsx
interface Props {
  title: string;
  body?: string;
  primaryCta?: { label: string; href: string };
  secondaryCta?: { label: string; href: string };
  icon?: React.ReactNode;
}

export function EmptyState({ title, body, primaryCta, secondaryCta, icon }: Props) {
  return (
    <div className="flex flex-col items-center justify-center py-12 px-6 text-center space-y-3 border border-dashed rounded-md bg-muted/20">
      {icon && <div className="text-muted-foreground">{icon}</div>}
      <h3 className="text-sm font-semibold">{title}</h3>
      {body && <p className="text-xs text-muted-foreground max-w-sm">{body}</p>}
      <div className="flex gap-2 pt-2">
        {primaryCta && (
          <a href={primaryCta.href} className="px-3 py-1.5 text-xs font-medium bg-primary text-primary-foreground rounded-md">
            {primaryCta.label}
          </a>
        )}
        {secondaryCta && (
          <a href={secondaryCta.href} className="px-3 py-1.5 text-xs font-medium border rounded-md hover:bg-muted">
            {secondaryCta.label}
          </a>
        )}
      </div>
    </div>
  );
}
```

### T11.2 — Animation hooks

Wrap content in `<StaggerReveal>` so when empty state appears, the title + body + CTAs animate in sequentially.

Or apply `<NumberTicker>` if values animate up from 0.

### T11.3 — Apply across pages

For each empty list:
- Dashboard pending transfers: `<EmptyState title={...} primaryCta={{label: "Add expense", href: "cash-out/new"}} secondaryCta={{label: "Invite member", href: "members"}} />`
- Finance Expenses tab (zero cash-outs)
- Finance Transfers tab
- Finance Recurring tab
- Members list (zero members but 1 ghost)
- Notifications (zero)
- Members list (zero)

Each ~10 LOC replacement.

### T11.4 — Tests

`EmptyState.test.tsx`: renders title + body + primary CTA + secondary CTA. Animations do not break SSR.

---

## Verification

- [ ] `grep -rn "TODO\|placeholder" frontend/app/ frontend/components/` returns hits only inside `<EmptyState>` (acceptable; or empty)
- [ ] All major lists have `<EmptyState>` for empty array
- [ ] Each empty state has at least 1 CTA
- [ ] `bun test` + lint pass

## Done when

Empty states everywhere, animated, dual CTA ready.

Phase 12 verifies all 4 gates.
