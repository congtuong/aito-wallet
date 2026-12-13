"use client";

import { Activity as ActivityIcon } from "lucide-react";

export type ActivityFilter = "expenses" | "payments" | "transfers" | "audit";

export interface ActivityFilterOption {
  value: ActivityFilter;
  label: string;
  icon: typeof ActivityIcon;
}

/** Server totals per slice. Slices overlap, so there is no "all" sum. */
export type ActivityCounts = Record<ActivityFilter, number>;

interface ActivityFilterBarProps {
  filters: ActivityFilterOption[];
  active: ActivityFilter;
  onChange: (v: ActivityFilter) => void;
  counts?: ActivityCounts;
}

export function ActivityFilterBar({
  filters,
  active,
  onChange,
  counts,
}: ActivityFilterBarProps) {
  return (
    <div className="flex w-full flex-wrap items-center gap-1 rounded-xl border border-border bg-muted/40 p-1 sm:w-fit">
      {filters.map((f) => {
        const Icon = f.icon;
        const selected = active === f.value;
        const count = counts?.[f.value];
        return (
          <button
            key={f.value}
            type="button"
            onClick={() => onChange(f.value)}
            aria-pressed={selected}
            className={`flex items-center gap-1.5 whitespace-nowrap rounded-md px-3 py-1.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background ${
              selected
                ? "bg-card text-foreground shadow-sm"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            <Icon className="h-3.5 w-3.5" />
            {f.label}
            {count !== undefined && (
              <span
                className={`rounded-full px-1.5 py-0.5 text-[10px] tabular-nums ${
                  selected
                    ? "bg-muted text-muted-foreground"
                    : "bg-background/70 text-muted-foreground"
                }`}
              >
                {count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
