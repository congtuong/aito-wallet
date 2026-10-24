"use client";

import { Repeat } from "lucide-react";
import type { Translate } from "./translate";

interface RecurringTabSummaryProps {
  t: Translate;
  total: number;
  active: number;
  paused: number;
}

export function RecurringTabSummary({
  t,
  total,
  active,
  paused,
}: RecurringTabSummaryProps) {
  if (total === 0) return null;
  return (
    <div className="flex items-center gap-3 text-xs text-muted-foreground">
      <Repeat className="h-3.5 w-3.5" />
      <span>{t("recurring.summary.total", { count: total })}</span>
      <span className="h-3 w-px bg-border" />
      <span className="text-accent dark:text-accent font-medium">
        {t("recurring.summary.active", { count: active })}
      </span>
      {paused > 0 && (
        <>
          <span className="h-3 w-px bg-border" />
          <span className="text-accent dark:text-accent font-medium">
            {t("recurring.summary.paused", { count: paused })}
          </span>
        </>
      )}
    </div>
  );
}
