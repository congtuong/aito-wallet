# Phase 3 — Form Consolidation (Inputs, Pickers, Splits)

**Goal**: 3 shared primitives (AmountInput, MemberPicker, SplitEditor) replace duplicated inline forms across cash-out, transfer, recurring, settings.

**Skills invoked**:
- `ak-frontend-development` (form patterns, controlled inputs, shadcn form primitives)

**Files touched**: ~6 new + ~10 consumers refactored. Net LOC −400.

---

## Tasks

### T3.1 — `<AmountInput>` primitive

`frontend/components/forms/AmountInput.tsx`:

```tsx
"use client";
import { NumericFormat } from "react-number-format";

interface Props {
  value: number;
  onChange: (n: number) => void;
  placeholder?: string;
  className?: string;
  autoFocus?: boolean;
}

export function AmountInput({ value, onChange, placeholder, className, autoFocus }: Props) {
  return (
    <NumericFormat
      thousandSeparator="."
      decimalSeparator=","
      value={value}
      onValueChange={(v) => onChange(v.floatValue ?? 0)}
      placeholder={placeholder}
      className={`font-semibold tabular-nums ${className ?? ""}`}
      autoFocus={autoFocus}
    />
  );
}
```

### T3.2 — `<MemberPicker>` primitive

`frontend/components/forms/MemberPicker.tsx`:

```tsx
"use client";
import { Avatar, AvatarImage } from "@/lib/ui/avatar";
import { Checkbox } from "@/lib/ui/checkbox";
import { StaggerReveal } from "@/components/motion/StaggerReveal";

interface Member { id: string; name: string; avatarUrl?: string | null; }

interface Props {
  members: Member[];
  selected: Set<string>;
  onToggle: (id: string) => void;
  cols?: 2 | 3 | 4;
}

export function MemberPicker({ members, selected, onToggle, cols = 2 }: Props) {
  return (
    <StaggerReveal stagger={0.04} selector={`:scope > [data-mp]`}>
      <div className={`grid grid-cols-${cols} gap-2`}>
        {members.map((m) => (
          <label key={m.id} data-mp className={`flex items-center gap-2 p-2 rounded-md border cursor-pointer transition-colors ${selected.has(m.id) ? "border-primary bg-primary/5" : "border-border"}`}>
            <Checkbox checked={selected.has(m.id)} onCheckedChange={() => onToggle(m.id)} />
            <Avatar className="h-6 w-6">
              {m.avatarUrl && <AvatarImage src={m.avatarUrl} />}
            </Avatar>
            <span className="text-sm truncate">{m.name}</span>
          </label>
        ))}
      </div>
    </StaggerReveal>
  );
}
```

### T3.3 — `<SplitEditor>` primitive

`frontend/components/forms/SplitEditor.tsx`:

```tsx
"use client";
import { useMemo } from "react";
import { AmountInput } from "./AmountInput";

interface Member { id: string; name: string; }

interface Props {
  members: Member[];
  mode: "equal" | "exact" | "percent" | "shares";
  splits: Record<string, number>;
  amount: number;
  onChange: (splits: Record<string, number>) => void;
}

export function SplitEditor({ members, mode, splits, amount, onChange }: Props) {
  const total = useMemo(() => Object.values(splits).reduce((a, b) => a + b, 0), [splits]);

  return (
    <div className="space-y-2">
      {mode === "equal" && members.map((m) => null)}
      {mode === "exact" && members.map((m) => (
        <div key={m.id} className="flex items-center gap-2">
          <span className="text-sm flex-1">{m.name}</span>
          <AmountInput value={splits[m.id] ?? 0} onChange={(n) => onChange({ ...splits, [m.id]: n })} />
        </div>
      ))}
      <div className="text-xs text-muted-foreground tabular-nums">Total: {total.toLocaleString("vi-VN")} / {amount.toLocaleString("vi-VN")} {Math.abs(total - amount) < 1 ? "✓" : "⚠"}</div>
    </div>
  );
}
```

### T3.4 — Refactor consumers

Swap inline inputs/pickers for primitives in:
- `finance/page.tsx` (cash-out form)
- `transfers/page.tsx` (transfer form, if still exists; P5 may delete)
- `recurring/page.tsx` (recurring form, if still exists)
- `settings/group/[id]/page.tsx` (member join, P7 may delete)

Each replacement: single import + simpler JSX.

### T3.5 — Tests

`frontend/components/forms/__tests__/AmountInput.test.tsx`, `MemberPicker.test.tsx`, `SplitEditor.test.tsx`.

Verify:
- AmountInput enforces integer VND
- MemberPicker single/multi toggle
- SplitEditor total reconciliation warning when off

### T3.6 — Re-export `formatVnd` from `frontend/lib/helpers/format.ts`

Per validation decision 7. Keep plan imports clean (`@/lib/helpers/format`) without churning `lib/api.ts` callers.

`frontend/lib/helpers/format.ts`:

```typescript
// Re-export so phases and primitives import from a stable surface.
export { formatVnd } from "./api";
```

Verify `import { formatVnd } from "@/lib/helpers/format"` resolves in dashboard, finance, members, settings pages.

---

## Verification

- [ ] `bun test` passes
- [ ] `bun run lint` passes
- [ ] No `formatVnd(` inline transforms anywhere — only `formatVnd()` + `<AmountInput>`
- [ ] No two `MemberPicker`-shaped inline render blocks in codebase
- [ ] `wc -l` of all cash-out/transfer/recurring forms combined ≤400

## Done when

3 primitives live. Every integer/currency input uses `<AmountInput>`. Every member selection uses `<MemberPicker>`. Every split uses `<SplitEditor>`.

Phases 4-8 build forms on these primitives.
