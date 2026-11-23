"use client";

import { ArrowDownLeft, ArrowUpRight, Clock, Scale } from "lucide-react";

import { Card, CardContent } from "@/components/cash-out/ui/card";
import { formatVnd } from "@/lib/api/format";
import { useLocale } from "@/components/members/context/locale-context";

import type { OpenDebtTotals } from "./member-overview";

interface MemberKpiTilesProps {
  totals: OpenDebtTotals;
}

/**
 * The member's position in four numbers: what they still have to pay, what
 * is owed to them, the net, and how many incoming transfers the other side
 * has not confirmed. The sheet's charts and list explain these; the tiles
 * exist so the answer is readable before scrolling.
 */
export function MemberKpiTiles({ totals }: MemberKpiTilesProps) {
  const { t } = useLocale();

  const tiles = [
    {
      key: "owe",
      label: t("members.detail.kpi.owe"),
      value: totals.owe,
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
      value: totals.receive,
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
      value: Math.abs(totals.net),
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
      value: totals.awaitingCount,
      icon: Clock,
      tone: "text-amber-600 dark:text-amber-400",
      count: true,
      hint: t("members.detail.kpi.awaitingHint"),
    },
  ];

  return (
    <div
      className="grid grid-cols-2 gap-2.5 lg:grid-cols-4"
      data-testid="member-detail-kpis"
    >
      {tiles.map((tile) => (
        <Card key={tile.key} className="rounded-xl border-border bg-card">
          <CardContent className="p-3">
            <p className="flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
              <tile.icon className="h-3.5 w-3.5" />
              {tile.label}
            </p>
            <p
              className={`mt-1.5 font-semibold tabular-nums ${tile.tone} ${
                tile.count ? "text-lg" : "text-base"
              }`}
            >
              {tile.count ? tile.value : formatVnd(tile.value)}
            </p>
            <p className="mt-0.5 text-[11px] leading-snug text-muted-foreground">
              {tile.hint}
            </p>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
