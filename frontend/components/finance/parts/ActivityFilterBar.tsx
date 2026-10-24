"use client";

import { Activity as ActivityIcon } from "lucide-react";

export type ActivityFilter =
  | "all"
  | "expenses"
  | "payments"
  | "transfers"
  | "audit";

export interface ActivityFilterOption {
  value: ActivityFilter;
  label: string;
  icon: typeof ActivityIcon;
}

interface ActivityFilterBarProps {
  filters: ActivityFilterOption[];
  active: ActivityFilter;
  onChange: (v: ActivityFilter) => void;
}

export function ActivityFilterBar({
  filters,
  active,
  onChange,
}: ActivityFilterBarProps) {
  return (
    <div className="inline-flex items-center gap-1 p-1 rounded-xl border border-border bg-muted/40 w-full sm:w-fit overflow-x-auto">
      {filters.map((f) => {
        const Icon = f.icon;
        const selected = active === f.value;
        return (
          <button
            key={f.value}
            type="button"
            onClick={() => onChange(f.value)}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-colors whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background ${
              selected
                ? "bg-card text-foreground shadow-sm"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            <Icon className="h-3.5 w-3.5" />
            {f.label}
          </button>
        );
      })}
    </div>
  );
}
