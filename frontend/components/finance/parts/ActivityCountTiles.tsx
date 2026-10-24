"use client";

import type { ActivityFilterOption } from "./ActivityFilterBar";
import type { Translate } from "./translate";

export interface ActivityCounts {
  expenses: number;
  payments: number;
  transfers: number;
  audit: number;
}

interface ActivityCountTilesProps {
  t: Translate;
  filters: ActivityFilterOption[];
  counts: ActivityCounts;
  onSelect: (value: ActivityFilterOption["value"]) => void;
}

export function ActivityCountTiles({
  t,
  filters,
  counts,
  onSelect,
}: ActivityCountTilesProps) {
  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
      {filters
        .filter((f) => f.value !== "all")
        .map((f) => {
          const Icon = f.icon;
          const count = counts[f.value as keyof typeof counts] ?? 0;
          const empty = count === 0;
          return (
            <button
              key={f.value}
              type="button"
              onClick={() => onSelect(f.value)}
              className={`text-left rounded-xl border border-border bg-card p-4 transition-colors hover:border-primary/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background ${
                empty ? "opacity-70" : ""
              }`}
            >
              <div className="flex items-center justify-between gap-3">
                <div className="min-w-0">
 <p className="text-xs font-medium text-muted-foreground truncate">
                    {f.label}
                  </p>
                  <p className="text-xl font-semibold tabular-nums mt-1">{count}</p>
                </div>
                <div className="h-9 w-9 rounded-lg bg-muted text-muted-foreground flex items-center justify-center shrink-0">
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              <p className="text-[10px] text-muted-foreground mt-2">
                {empty ? t("finance.activity.empty") : t("finance.activity.open")}
              </p>
            </button>
          );
        })}
    </div>
  );
}
