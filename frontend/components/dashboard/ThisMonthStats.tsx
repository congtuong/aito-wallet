"use client";

import { ArrowDownLeft, ArrowUpRight, Clock3, TrendingUp, Users } from "lucide-react";
import { Card, CardContent } from "@/components/cash-out/ui/card";
import { formatVnd } from "@/lib/api";
import { useLocale } from "@/components/members/context/locale-context";
import type { ReportSummary } from "@/components/dashboard/types/report";

interface ThisMonthStatsProps {
  reportSummary: ReportSummary | null;
  memberCount: number;
  pendingApprovalCount?: number;
  pendingApprovalAmount?: number;
}

export function ThisMonthStats({
  reportSummary,
  memberCount,
  pendingApprovalCount = 0,
  pendingApprovalAmount = 0,
}: ThisMonthStatsProps) {
  const { t } = useLocale();

  const inflow = reportSummary?.total_payments ?? 0;
  const outflow = reportSummary?.total_cash_outs ?? 0;
  const net = inflow - outflow;

  const tiles: Array<{
    key: string;
    label: string;
    value: string;
    helper: string;
    icon: typeof ArrowDownLeft;
    tone: string;
    fullWidth?: boolean;
  }> = [
    {
      key: "inflow",
      label: t("dashboard.month.inflow"),
      value: formatVnd(inflow),
      helper: t("dashboard.month.helperInflow"),
      icon: ArrowDownLeft,
      tone: "text-accent",
    },
    {
      key: "outflow",
      label: t("dashboard.month.outflow"),
      value: formatVnd(outflow),
      helper: t("dashboard.month.helperOutflow"),
      icon: ArrowUpRight,
      tone: "text-destructive",
    },
    {
      key: "net",
      label: t("dashboard.month.net"),
      value: formatVnd(net),
      helper: t("dashboard.month.helperNet"),
      icon: TrendingUp,
      tone: net >= 0 ? "text-accent" : "text-destructive",
    },
    {
      key: "members",
      label: t("dashboard.month.members"),
      value: String(memberCount),
      helper: t("dashboard.month.helperMembers"),
      icon: Users,
      tone: "text-muted-foreground",
    },
  ];

  if (pendingApprovalCount > 0) {
    tiles.push({
      key: "pendingApprovals",
      label: t("dashboard.month.pendingApprovals"),
      value: String(pendingApprovalCount),
      helper: t("dashboard.month.helperPendingApprovals", {
        amount: formatVnd(pendingApprovalAmount),
      }),
      icon: Clock3,
      tone: "text-amber-600",
      fullWidth: true,
    });
  }

  return (
    <div className="grid grid-cols-2 gap-3">
      {tiles.map((tile) => {
        const Icon = tile.icon;
        return (
          <Card
            key={tile.key}
            data-portfolio-card
            className={`rounded-xl border border-border/70 bg-card ${
              tile.fullWidth ? "col-span-2" : ""
            }`}
          >
            <CardContent className="p-4">
              <div className="flex items-center justify-between gap-2">
                <p className="truncate text-xs font-medium text-muted-foreground">
                  {tile.label}
                </p>
                <Icon
                  className={`h-4 w-4 shrink-0 ${tile.tone}`}
                  aria-hidden="true"
                />
              </div>
              <p className="mt-2 text-xl font-semibold tracking-tight tabular-nums text-foreground">
                {tile.value}
              </p>
              <p className="mt-1 truncate text-[11px] text-muted-foreground">
                {tile.helper}
              </p>
            </CardContent>
          </Card>
        );
      })}
    </div>
  );
}
