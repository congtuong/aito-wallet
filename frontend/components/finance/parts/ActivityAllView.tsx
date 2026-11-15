"use client";

import { Activity as ActivityIcon, ChevronRight } from "lucide-react";
import {
  ActivityCountTiles,
  type ActivityCounts,
} from "./ActivityCountTiles";
import type {
  ActivityFilter,
  ActivityFilterOption,
} from "./ActivityFilterBar";
import { activityEntityLabel, statusLabel } from "../helpers/finance-status";
import type { ActivityLogResponse } from "@/components/members/types/activity";
import type { Translate } from "./translate";

interface ActivityAllViewProps {
  t: Translate;
  intlLocale: string;
  filters: ActivityFilterOption[];
  counts: ActivityCounts;
  totalCount: number;
  last24h: number;
  active: ActivityFilter;
  onChange: (v: ActivityFilter) => void;
  recent: ActivityLogResponse[];
}

export function ActivityAllView({
  t,
  intlLocale,
  filters,
  counts,
  totalCount,
  last24h,
  onChange,
  recent,
}: ActivityAllViewProps) {
  const formatter = new Intl.DateTimeFormat(intlLocale, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h2 className="text-sm font-semibold text-foreground">
            {t("finance.overview.recordsTitle")}
          </h2>
          <p className="mt-0.5 text-xs text-muted-foreground">
            {t("finance.overview.recordsHint")}
          </p>
        </div>
        <div className="flex items-center gap-3 text-xs text-muted-foreground">
          <ActivityIcon className="h-3.5 w-3.5" />
          <span>
            {t("finance.activity.summary.total", { count: totalCount })}
          </span>
          {last24h > 0 && (
            <>
              <span className="h-3 w-px bg-border" />
              <span className="font-medium text-foreground">
                {t("finance.activity.summary.last24h", { count: last24h })}
              </span>
            </>
          )}
        </div>
      </div>

      <ActivityCountTiles
        t={t}
        filters={filters}
        counts={counts}
        onSelect={onChange}
      />

      <div className="rounded-xl border border-border/70 bg-card">
        <div className="flex items-center justify-between border-b border-border/60 px-4 py-3">
          <p className="text-xs font-medium text-muted-foreground">
            {t("dashboard.recent.title")}
          </p>
          <button
            type="button"
            onClick={() => onChange("audit")}
            className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
          >
            {t("dashboard.recent.seeAll")}
            <ChevronRight className="h-3 w-3" />
          </button>
        </div>

        {recent.length === 0 ? (
          <p className="px-4 py-10 text-center text-sm text-muted-foreground">
            {t("finance.activity.empty")}
          </p>
        ) : (
          <ul className="divide-y divide-border/50">
            {recent.map((log) => (
              <li
                key={log.id}
                className="flex items-center justify-between gap-3 px-4 py-2.5"
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-foreground">
                    {statusLabel(log.action, "activity", t)}
                  </p>
                  <p className="truncate text-xs text-muted-foreground">
                    {log.member_name ?? "—"} ·{" "}
                    {activityEntityLabel(log.entity_type, t)}
                  </p>
                </div>
                <time
                  className="shrink-0 text-[11px] tabular-nums text-muted-foreground"
                  dateTime={log.created_at}
                >
                  {formatter.format(new Date(log.created_at))}
                </time>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
