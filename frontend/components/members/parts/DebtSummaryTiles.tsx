"use client";

import type { ReactNode } from "react";
import { ArrowUpRight, ArrowDownLeft } from "lucide-react";
import { formatVnd } from "@/lib/api/format";

type Translate = (key: string) => string;

interface SummaryTileProps {
  label: string;
  amount: number;
  tone: "destructive" | "emerald";
  icon: ReactNode;
}

function SummaryTile({
  label,
  amount,
  tone,
  icon,
}: SummaryTileProps) {
  const toneClass =
    tone === "destructive"
      ? "text-destructive"
      : "text-accent dark:text-accent";
  return (
    <div className="rounded-lg border border-border bg-card p-3 space-y-1">
      <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
        {icon}
        <span>{label}</span>
      </div>
      <p className={`text-lg font-semibold tabular-nums ${toneClass}`}>
        {formatVnd(Math.abs(amount))}
      </p>
    </div>
  );
}

interface DebtSummaryTilesProps {
  t: Translate;
  totalOwed: number;
  totalOwedBy: number;
  net: number;
}

export function DebtSummaryTiles({
  t,
  totalOwed,
  totalOwedBy,
  net,
}: DebtSummaryTilesProps) {
  return (
    <div className="grid grid-cols-3 gap-3 pt-4">
      <SummaryTile
        label={t("debts.iOwe") || "I owe"}
        amount={totalOwed}
        tone="destructive"
        icon={<ArrowUpRight className="h-4 w-4" />}
      />
      <SummaryTile
        label={t("debts.owedToMe") || "Owed to me"}
        amount={totalOwedBy}
        tone="emerald"
        icon={<ArrowDownLeft className="h-4 w-4" />}
      />
      <SummaryTile
        label={t("debts.netPosition") || "Net"}
        amount={net}
        tone={net >= 0 ? "emerald" : "destructive"}
        icon={null}
      />
    </div>
  );
}
