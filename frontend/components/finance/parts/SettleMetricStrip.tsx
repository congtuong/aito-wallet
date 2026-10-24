"use client";

import { memo } from "react";
import { ArrowDownLeft, ArrowUpRight, Hourglass } from "lucide-react";
import { formatVnd } from "@/lib/api";
import type { Translate } from "./translate";

interface MetricChipProps {
  label: string;
  value: string;
  tone: "destructive" | "emerald" | "amber";
  icon: React.ReactNode;
}

// Memoized so the dashboard can re-render without re-painting every chip.
// Props are scalars (string/number/node identity) — stable equality is cheap.
const MetricChip = memo(function MetricChip({
  label,
  value,
  tone,
  icon,
}: MetricChipProps) {
  const toneClasses = {
    destructive: "text-destructive",
    emerald: "text-accent",
    amber: "text-accent",
  }[tone];
  return (
    <div className="flex flex-col items-center gap-1 rounded-lg border border-border bg-card p-3">
      <div
        className={`flex items-center gap-1 text-[10px] uppercase tracking-wider text-muted-foreground ${toneClasses}`}
      >
        {icon}
        {label}
      </div>
      <p className={`text-sm font-semibold tabular-nums ${toneClasses}`}>
        {value}
      </p>
    </div>
  );
});

interface SettleMetricStripProps {
  t: Translate;
  remainingDebt: number | undefined;
  credit: number | undefined;
  progressingCount: number | undefined;
  partiallyPaidCount: number | undefined;
}

export function SettleMetricStrip({
  t,
  remainingDebt,
  credit,
  progressingCount,
  partiallyPaidCount,
}: SettleMetricStripProps) {
  const awaitingVerification =
    (progressingCount || 0) + (partiallyPaidCount || 0);

  return (
    <div className="animate-summary grid grid-cols-3 gap-3 text-center">
      <MetricChip
        label={t("debts.summary.remainingDebt")}
        value={formatVnd(remainingDebt || 0)}
        tone="destructive"
        icon={<ArrowUpRight className="h-3.5 w-3.5" />}
      />
      <MetricChip
        label={t("debts.summary.credit")}
        value={formatVnd(credit || 0)}
        tone="emerald"
        icon={<ArrowDownLeft className="h-3.5 w-3.5" />}
      />
      <MetricChip
        label={t("debts.summary.awaitingVerification")}
        value={String(awaitingVerification)}
        tone="amber"
        icon={<Hourglass className="h-3.5 w-3.5" />}
      />
    </div>
  );
}
