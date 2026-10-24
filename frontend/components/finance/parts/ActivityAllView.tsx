"use client";

import { Activity as ActivityIcon } from "lucide-react";
import {
  ActivityCountTiles,
  type ActivityCounts,
} from "./ActivityCountTiles";
import {
  ActivityFilterBar,
  type ActivityFilter,
  type ActivityFilterOption,
} from "./ActivityFilterBar";
import type { Translate } from "./translate";

interface ActivityAllViewProps {
  t: Translate;
  filters: ActivityFilterOption[];
  counts: ActivityCounts;
  totalCount: number;
  last24h: number;
  active: ActivityFilter;
  onChange: (v: ActivityFilter) => void;
}

export function ActivityAllView({
  t,
  filters,
  counts,
  totalCount,
  last24h,
  active,
  onChange,
}: ActivityAllViewProps) {
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3 text-xs text-muted-foreground">
        <ActivityIcon className="h-3.5 w-3.5" />
        <span>{t("finance.activity.summary.total", { count: totalCount })}</span>
        {last24h > 0 && (
          <>
            <span className="h-3 w-px bg-border" />
            <span className="text-foreground font-medium">
              {t("finance.history.summary.last24h", { count: last24h })}
            </span>
          </>
        )}
      </div>
      <ActivityCountTiles
        t={t}
        filters={filters}
        counts={counts}
        onSelect={onChange}
      />
      <ActivityFilterBar filters={filters} active={active} onChange={onChange} />
    </div>
  );
}
