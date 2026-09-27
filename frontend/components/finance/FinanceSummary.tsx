"use client";

import { useMemo } from "react";
import {
  ArrowDownRight,
  ArrowUpRight,
  ClipboardList,
  Receipt,
} from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { formatVnd } from "@/lib/api";
import { useLocale } from "@/lib/locale-context";
import { NumberTicker } from "@/components/motion/NumberTicker";
import type { CashOutResponse, TransferResponse } from "@/lib/types";

interface Props {
  expenses: CashOutResponse[];
  transfers: TransferResponse[];
  currentMemberId: string | null;
}

// Compact KPI strip above the finance tabs.
// Pure-presentation roll-up of the data already loaded on the page so the first
// glance tells the user: how much went out, where they stand, what's waiting.
export function FinanceSummary({ expenses, transfers, currentMemberId }: Props) {
  const { t } = useLocale();

  const stats = useMemo(() => {
    const now = new Date();
    const monthStart = new Date(now.getFullYear(), now.getMonth(), 1).getTime();

    const spentThisMonth = expenses.reduce((sum, e) => {
      const ts = new Date(e.created_at).getTime();
      return ts >= monthStart ? sum + (e.total_amount || 0) : sum;
    }, 0);

    const openExpenses = expenses.filter(
      (e) => e.status !== "closed" && e.status !== "cancelled",
    ).length;

    let netPosition = 0;
    let pendingOutgoingCount = 0;
    let pendingOutgoingAmount = 0;

    for (const tr of transfers) {
      if (!currentMemberId) continue;
      if (tr.status === "pending" && tr.from_member_id === currentMemberId) {
        pendingOutgoingCount += 1;
        pendingOutgoingAmount += tr.amount || 0;
      }
      // Net position across all non-cancelled/rejected movements.
      if (tr.status === "cancelled" || tr.status === "rejected") continue;
      if (tr.from_member_id === currentMemberId) netPosition -= tr.amount || 0;
      if (tr.to_member_id === currentMemberId) netPosition += tr.amount || 0;
    }

    return {
      spentThisMonth,
      openExpenses,
      netPosition,
      pendingOutgoingCount,
      pendingOutgoingAmount,
    };
  }, [expenses, transfers, currentMemberId]);

  const netIsPositive = stats.netPosition > 0;
  const netIsZero = stats.netPosition === 0;

  return (
    <div className="grid gap-3 grid-cols-2 lg:grid-cols-4">
      {/* Month spend */}
      <Card className="rounded-xl border border-border bg-card">
        <CardContent className="p-4 md:p-5">
          <div className="flex items-start justify-between gap-3">
            <div className="space-y-1 min-w-0">
              <p className="text-[10px] md:text-xs font-medium uppercase tracking-wider text-muted-foreground">
                {t("finance.summary.monthSpend")}
              </p>
              <p className="text-xl md:text-2xl font-semibold tracking-tight tabular-nums truncate">
                <NumberTicker value={stats.spentThisMonth} format={formatVnd} />
              </p>
            </div>
            <div className="h-9 w-9 rounded-lg bg-destructive/10 text-destructive flex items-center justify-center shrink-0">
              <ArrowUpRight className="h-4 w-4" />
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Net position */}
      <Card className="rounded-xl border border-border bg-card">
        <CardContent className="p-4 md:p-5">
          <div className="flex items-start justify-between gap-3">
            <div className="space-y-1 min-w-0">
              <p className="text-[10px] md:text-xs font-medium uppercase tracking-wider text-muted-foreground">
                {t("finance.summary.netPosition")}
              </p>
              <p
                className={`text-xl md:text-2xl font-semibold tracking-tight tabular-nums truncate ${
                  netIsZero
                    ? "text-foreground"
                    : netIsPositive
                      ? "text-emerald-600 dark:text-emerald-400"
                      : "text-destructive"
                }`}
              >
                {netIsZero ? (
                  "—"
                ) : (
                  <>
                    {netIsPositive ? "+" : "−"}
                    <NumberTicker
                      value={Math.abs(stats.netPosition)}
                      format={formatVnd}
                    />
                  </>
                )}
              </p>
              <p className="text-xs text-muted-foreground">
                {netIsZero
                  ? t("finance.summary.allSettled")
                  : netIsPositive
                    ? t("finance.summary.youAreOwed")
                    : t("finance.summary.youOwe")}
              </p>
            </div>
            <div
              className={`h-9 w-9 rounded-lg flex items-center justify-center shrink-0 ${
                netIsZero
                  ? "bg-muted text-muted-foreground"
                  : netIsPositive
                    ? "bg-emerald-500/10 text-emerald-600"
                    : "bg-destructive/10 text-destructive"
              }`}
            >
              <ArrowDownRight
                className={`h-4 w-4 ${netIsPositive ? "" : "rotate-180"}`}
              />
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Pending outgoing */}
      <Card className="rounded-xl border border-border bg-card">
        <CardContent className="p-4 md:p-5">
          <div className="flex items-start justify-between gap-3">
            <div className="space-y-1 min-w-0">
              <p className="text-[10px] md:text-xs font-medium uppercase tracking-wider text-muted-foreground">
                {t("finance.summary.pendingOutgoing")}
              </p>
              <p className="text-xl md:text-2xl font-semibold tracking-tight tabular-nums">
                <NumberTicker value={stats.pendingOutgoingCount} />
              </p>
              {stats.pendingOutgoingCount > 0 && (
                <p className="text-xs text-muted-foreground truncate">
                  {formatVnd(stats.pendingOutgoingAmount)}
                </p>
              )}
            </div>
            <div className="h-9 w-9 rounded-lg bg-amber-500/10 text-amber-600 flex items-center justify-center shrink-0">
              <Receipt className="h-4 w-4" />
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Open expenses */}
      <Card className="rounded-xl border border-border bg-card">
        <CardContent className="p-4 md:p-5">
          <div className="flex items-start justify-between gap-3">
            <div className="space-y-1 min-w-0">
              <p className="text-[10px] md:text-xs font-medium uppercase tracking-wider text-muted-foreground">
                {t("finance.summary.openExpenses")}
              </p>
              <p className="text-xl md:text-2xl font-semibold tracking-tight tabular-nums">
                <NumberTicker value={stats.openExpenses} />
              </p>
              <p className="text-xs text-muted-foreground truncate">
                {t("finance.summary.unsettled")}
              </p>
            </div>
            <div className="h-9 w-9 rounded-lg bg-muted text-muted-foreground flex items-center justify-center shrink-0">
              <ClipboardList className="h-4 w-4" />
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
