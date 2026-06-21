"use client";

import { ArrowDownLeft, ArrowUpRight, TrendingUp, Users } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { formatVnd } from "@/lib/api";
import { useLocale } from "@/lib/locale-context";
import type { ReportSummary } from "@/lib/types";

interface ThisMonthStatsProps {
  reportSummary: ReportSummary | null;
  memberCount: number;
}

export function ThisMonthStats({
  reportSummary,
  memberCount,
}: ThisMonthStatsProps) {
  const { t } = useLocale();

  const inflow = reportSummary?.total_payments ?? 0;
  const outflow = reportSummary?.total_cash_outs ?? 0;
  const net = inflow - outflow;

  const tiles = [
    {
      key: "inflow",
      label: t("dashboard.month.inflow"),
      value: formatVnd(inflow),
      helper: t("dashboard.month.helperInflow"),
      icon: ArrowDownLeft,
      tone: "text-emerald-600",
      bg: "bg-emerald-500/10",
    },
    {
      key: "outflow",
      label: t("dashboard.month.outflow"),
      value: formatVnd(outflow),
      helper: t("dashboard.month.helperOutflow"),
      icon: ArrowUpRight,
      tone: "text-destructive",
      bg: "bg-destructive/10",
    },
    {
      key: "net",
      label: t("dashboard.month.net"),
      value: formatVnd(net),
      helper: t("dashboard.month.helperNet"),
      icon: TrendingUp,
      tone: net >= 0 ? "text-emerald-600" : "text-destructive",
      bg: net >= 0 ? "bg-emerald-500/10" : "bg-destructive/10",
    },
    {
      key: "members",
      label: t("dashboard.month.members"),
      value: String(memberCount),
      helper: t("dashboard.month.helperMembers"),
      icon: Users,
      tone: "text-blue-600",
      bg: "bg-blue-500/10",
    },
  ];

  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      {tiles.map((tile) => {
        const Icon = tile.icon;
        return (
          <Card
            key={tile.key}
            data-portfolio-card
            className="rounded-xl border border-border bg-card"
          >
            <CardContent className="p-4">
              <div className="flex items-start justify-between">
                <div className="space-y-1">
                  <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
                    {tile.label}
                  </p>
                  <p className="text-xl font-semibold tracking-tight tabular-nums text-foreground">
                    {tile.value}
                  </p>
                </div>
                <div
                  className={`h-8 w-8 rounded-lg flex items-center justify-center shrink-0 ${tile.bg}`}
                >
                  <Icon className={`h-4 w-4 ${tile.tone}`} />
                </div>
              </div>
              <p className="text-xs text-muted-foreground mt-2">{tile.helper}</p>
            </CardContent>
          </Card>
        );
      })}
    </div>
  );
}
