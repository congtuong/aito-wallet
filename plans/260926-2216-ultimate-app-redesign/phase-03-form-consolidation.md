# Phase 3 — Form Consolidation (SplitEditor, MemberPicker)

**Goal**: Extract shared form primitives. Reduce 4 forms' duplication.

**Files touched**: ~6. Net LOC −400.

**Reference**: research-260926-2216 §Pattern 6 (inline edit + progressive disclosure).

---

## Tasks

### T3.1 — Audit form duplication

```bash
wc -l frontend/components/CashOutForm.tsx \
      frontend/components/LineItemsForm.tsx \
      frontend/components/MemberForm.tsx \
      frontend/components/RecurringCashOutForm.tsx
```

Confirm common patterns:
- Member picker (multi-select with avatar)
- Split strategy editor (equal / custom / percentage)
- Amount input (VND integer + formatting)
- Date picker
- Note textarea

### T3.2 — Create `<AmountInput>` component

`frontend/components/ui/amount-input.tsx`:

```typescript
"use client";
import { Input } from "@/components/ui/input";
import { formatVnd, parseVnd } from "@/lib/api";

interface AmountInputProps {
  value: number;            // integer VND
  onChange: (v: number) => void;
  placeholder?: string;
  className?: string;
}

export function AmountInput({ value, onChange, ...props }: AmountInputProps) {
  return (
    <Input
      type="text"
      inputMode="numeric"
      value={value === 0 ? "" : formatVnd(value)}
      onChange={(e) => {
        const n = parseVnd(e.target.value.replace(/[^\d]/g, ""));
        onChange(Number.isFinite(n) ? n : 0);
      }}
      className={`tabular-nums ${props.className ?? ""}`}
      {...props}
    />
  );
}
```

### T3.3 — Create `<MemberPicker>` component

`frontend/components/members/MemberPicker.tsx`:

```typescript
"use client";
import { Checkbox } from "@/components/ui/checkbox";
import { Avatar } from "@/components/ui/avatar";
import type { MemberResponse } from "@/lib/types";

interface MemberPickerProps {
  members: MemberResponse[];
  selected: string[];
  onChange: (ids: string[]) => void;
  layout?: "list" | "grid";
}

export function MemberPicker({ members, selected, onChange, layout = "list" }: MemberPickerProps) {
  const toggle = (id: string) =>
    onChange(selected.includes(id) ? selected.filter((s) => s !== id) : [...selected, id]);

  return (
    <div className={layout === "grid" ? "grid grid-cols-2 gap-2" : "divide-y"}>
      {members.map((m) => (
        <label key={m.id} className="flex items-center gap-3 p-2 hover:bg-muted/30 cursor-pointer">
          <Checkbox checked={selected.includes(m.id)} onCheckedChange={() => toggle(m.id)} />
          <Avatar name={m.display_name} src={m.avatar_url} />
          <span className="text-sm">{m.display_name}</span>
        </label>
      ))}
    </div>
  );
}
```

### T3.4 — Create `<SplitEditor>` component

`frontend/components/finance/SplitEditor.tsx`:

```typescript
"use client";
import { useState } from "react";
import { MemberPicker } from "@/components/members/MemberPicker";
import { AmountInput } from "@/components/ui/amount-input";
import type { MemberResponse } from "@/lib/types";

type Strategy = "equal" | "custom" | "percentage";

interface SplitEditorProps {
  members: MemberResponse[];
  totalAmount: number;
  strategy: Strategy;
  onStrategyChange: (s: Strategy) => void;
  selected: string[];          // member ids in the split
  onSelectedChange: (ids: string[]) => void;
}

export function SplitEditor({ members, totalAmount, strategy, onStrategyChange, selected, onSelectedChange }: SplitEditorProps) {
  // Strategy-specific rendering
  return (
    <div className="space-y-3">
      <div className="flex gap-1 rounded-md border p-1">
        {(["equal", "custom", "percentage"] as Strategy[]).map((s) => (
          <button
            key={s}
            onClick={() => onStrategyChange(s)}
            className={`flex-1 rounded px-2 py-1 text-xs ${strategy === s ? "bg-primary text-primary-foreground" : "text-muted-foreground"}`}
          >
            {s}
          </button>
        ))}
      </div>
      <MemberPicker members={members} selected={selected} onChange={onSelectedChange} />
      {strategy === "custom" && <CustomAmountEditor />}
      {strategy === "percentage" && <PercentageEditor />}
      <p className="text-xs text-muted-foreground">
        Total: {totalAmount.toLocaleString("vi-VN")} ₫ / split: {Math.round(totalAmount / Math.max(selected.length, 1)).toLocaleString("vi-VN")} ₫ each
      </p>
    </div>
  );
}
```

### T3.5 — Refactor `CashOutForm.tsx`

Replace inline member/split/amount sections with `<MemberPicker>`, `<SplitEditor>`, `<AmountInput>`. Drop ~150 LOC.

### T3.6 — Refactor `LineItemsForm.tsx`

Same treatment. Drop ~150 LOC.

### T3.7 — Refactor `RecurringCashOutForm.tsx`

Same. Drop ~50 LOC.

### T3.8 — Refactor `MemberForm.tsx`

Replace inline amount fields with `<AmountInput>`. Drop ~30 LOC.

---

## Verification

- [ ] `bun test` passes
- [ ] `wc -l frontend/components/CashOutForm.tsx` ≤240 (was 377)
- [ ] `wc -l frontend/components/LineItemsForm.tsx` ≤240 (was 374)
- [ ] `wc -l frontend/components/RecurringCashOutForm.tsx` ≤200 (was 248)
- [ ] `wc -l frontend/components/MemberForm.tsx` ≤110 (was 134)
- [ ] Manual smoke: record expense flow still works end-to-end

## Done when

4 forms share 3 base components. Visual parity preserved.

Phase 4 (dashboard pilot) uses these primitives.
