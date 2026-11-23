"use client";

import { ArrowDownLeft, ArrowUpRight, Clock, Scale } from "lucide-react";

import { Card, CardContent } from "@/components/cash-out/ui/card";
import { cn } from "@/components/parts/helpers/utils";
import { formatVnd } from "@/lib/api/format";
import { useLocale } from "@/components/members/context/locale-context";

import type { OpenDebtTotals } from "./member-overview";

interface MemberKpiTilesProps {
  totals: OpenDebtTotals;
}

/**
 * The member's position in four numbers, as one strip: what they still have
 * to pay, what is owed to them, the net, and how many incoming transfers the
 * other side has not confirmed. The charts and list below explain these.
 */
export function MemberKpiTiles({ totals }: MemberKpiTilesProps) {
  const { t } = useLocale();

  const tiles = [
    {
      key: "owe",
      label: t("members.detail.kpi.owe"),
      value: formatVnd(totals.owe),
      icon: ArrowUpRight,
      tone: "text-destructive",
      hint:
        totals.oweCount > 0
          ? t("members.detail.kpi.oweHint", { count: totals.oweCount })
          : t("members.detail.kpi.clear"),
    },
    {
      key: "receive",
      label: t("members.detail.kpi.receive"),
      value: formatVnd(totals.receive),
      icon: ArrowDownLeft,
      tone: "text-emerald-600 dark:text-emerald-400",
      hint:
        totals.receiveCount > 0
          ? t("members.detail.kpi.receiveHint", {
              count: totals.receiveCount,
            })
          : t("members.detail.kpi.clear"),
    },
    {
      key: "net",
      label: t("members.detail.kpi.net"),
      value: formatVnd(Math.abs(totals.net)),
      icon: Scale,
      tone: totals.net < 0 ? "text-destructive" : "text-foreground",
      hint:
        totals.net < 0
          ? t("members.detail.kpi.netOwe")
          : totals.net > 0
            ? t("members.detail.kpi.netReceive")
            : t("members.detail.kpi.netEven"),
    },
    {
      key: "awaiting",
      label: t("members.detail.kpi.awaiting"),
      value: String(totals.awaitingCount),
      icon: Clock,
      tone: "text-amber-600 dark:text-amber-400",
      hint: t("members.detail.kpi.awaitingHint"),
    },
  ];

  return (
    <Card
      className="rounded-xl border-border bg-card"
      data-testid="member-detail-kpis"
    >
      <CardContent className="grid grid-cols-2 p-0 lg:grid-cols-4">
        {tiles.map((tile, index) => (
          <div
            key={tile.key}
            className={cn(
              "min-w-0 p-3.5",
              index % 2 === 1 && "border-l border-border/60",
              index >= 2 && "border-t border-border/60 lg:border-t-0",
              index === 2 && "lg:border-l lg:border-border/60",
            )}
          >
            <p className="flex items-center gap-1.5 text-[11px] font-medium text-muted-foreground">
              <tile.icon className={cn("h-3.5 w-3.5", tile.tone)} />
              <span className="truncate">{tile.label}</span>
            </p>
            <p
              className={cn(
                "mt-1.5 truncate font-semibold tabular-nums",
                tile.key === "awaiting" ? "text-lg" : "text-base",
                tile.tone,
              )}
            >
              {tile.value}
            </p>
            <p className="mt-0.5 text-[11px] leading-snug text-muted-foreground">
              {tile.hint}
            </p>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}
