"use client";

import { ArrowUpRight, ChevronRight } from "lucide-react";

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
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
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
              aria-label={`${f.label}: ${count}. ${t("finance.activity.open")}`}
              className="group flex min-h-32 flex-col justify-between rounded-xl border border-border bg-card p-4 text-left transition-all hover:-translate-y-0.5 hover:border-primary/45 hover:shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="truncate text-xs font-medium text-muted-foreground">
                    {f.label}
                  </p>
                  <p className="mt-1 text-2xl font-semibold tabular-nums text-foreground">
                    {count}
                  </p>
                </div>
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-muted text-muted-foreground transition-colors group-hover:bg-primary/10 group-hover:text-primary">
                  <Icon className="h-4 w-4" />
                </span>
              </div>

              <div className="mt-4 flex items-center justify-between gap-2 border-t border-border/60 pt-2.5">
                <span className="text-[11px] font-medium text-muted-foreground">
                  {empty ? t("finance.activity.empty") : t("finance.activity.open")}
                </span>
                {empty ? (
                  <ArrowUpRight className="h-3.5 w-3.5 text-muted-foreground/60" />
                ) : (
                  <ChevronRight className="h-4 w-4 text-primary transition-transform group-hover:translate-x-0.5" />
                )}
              </div>
            </button>
          );
        })}
    </div>
  );
}
