"use client";
import { useMemo } from "react";
import { AmountInput } from "./AmountInput";

export interface SplitMember {
  id: string;
  name: string;
}

type SplitMode = "equal" | "exact" | "percent" | "shares";

interface Props {
  members: SplitMember[];
  mode: SplitMode;
  splits: Record<string, number>;
  amount: number;
  onChange: (splits: Record<string, number>) => void;
}

// Editor for "exact" amount splits; equal mode renders a read-only reconciliation line.
// Other modes can be wired later — interface stable.
export function SplitEditor({ members, mode, splits, amount, onChange }: Props) {
  const total = useMemo(
    () => Object.values(splits).reduce((a, b) => a + (Number(b) || 0), 0),
    [splits],
  );

  return (
    <div className="space-y-2">
      {mode === "equal" && (
        <div className="text-xs text-muted-foreground">
          Split equally across {members.length} member{members.length === 1 ? "" : "s"}:
          {" "}
          <span className="font-semibold tabular-nums">
            {members.length > 0
              ? Math.floor(amount / members.length).toLocaleString("vi-VN")
              : 0}
          </span>
          {" "}đ each
        </div>
      )}
      {mode === "exact" &&
        members.map((m) => (
          <div key={m.id} className="flex items-center gap-2">
            <span className="text-sm flex-1 truncate">{m.name}</span>
            <AmountInput
              value={splits[m.id] ?? 0}
              onChange={(n) => onChange({ ...splits, [m.id]: n })}
              className="w-32"
            />
          </div>
        ))}
      {mode === "exact" && (
        <div className="text-xs text-muted-foreground tabular-nums flex items-center gap-1">
          Total: {total.toLocaleString("vi-VN")} / {amount.toLocaleString("vi-VN")}{" "}
          <span aria-hidden>
            {Math.abs(total - amount) < 1 ? "✓" : "⚠"}
          </span>
        </div>
      )}
    </div>
  );
}
