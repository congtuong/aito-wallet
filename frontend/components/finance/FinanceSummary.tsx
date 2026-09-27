"use client";

import { useEffect, useState } from "react";
import {
  ArrowDownRight,
  ArrowUpRight,
  Hourglass,
  Receipt,
} from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { formatVnd, settlementApi, transferApi } from "@/lib/api";
import { useLocale } from "@/lib/locale-context";
import { NumberTicker } from "@/components/motion/NumberTicker";
import type { DebtSummaryResponse, SettlementBatchResponse } from "@/lib/types";

interface Props {
  tenantId: string;
  currentMemberId: string | null;
}

// Hero KPI strip — three user-actionable metrics only. Group-level figures
// (month spend, open expense count) and the duplicated SettlementQuickAccess
// banner have been removed; this strip answers one question: "where do I
// stand right now, and what needs me?".
export function FinanceSummary({ tenantId, currentMemberId }: Props) {
  const { t } = useLocale();
  const [summary, setSummary] = useState<DebtSummaryResponse | null>(null);
  const [activeSettlements, setActiveSettlements] = useState(0);
  const [pendingOutgoing, setPendingOutgoing] = useState(0);

  useEffect(() => {
    let cancelled = false;
    transferApi
      .debtSummary(tenantId)
      .then((data) => {
        if (!cancelled) setSummary(data);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [tenantId]);

  useEffect(() => {
    let cancelled = false;
    if (!currentMemberId) return;
    settlementApi
      .list(tenantId, undefined, "participant")
      .then((batches: SettlementBatchResponse[]) => {
        if (cancelled) return;
        // Active = anything that isn't paid/cancelled yet (pending/progressing).
        setActiveSettlements(
          batches.filter(
            (b) => b.status !== "paid" && b.status !== "cancelled",
          ).length,
        );
        // Pending outgoing = settlement batches where I am the debtor and the
        // batch hasn't been paid yet.
        setPendingOutgoing(
          batches.filter(
            (b) =>
              b.from_member_id === currentMemberId &&
              b.status !== "paid" &&
              b.status !== "cancelled",
          ).length,
        );
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [tenantId, currentMemberId]);

  const myRemaining = summary?.my_remaining_amount ?? 0;
  const myCredit = summary?.my_credit ?? 0;
  // Net position = credit I can claim minus what I still owe. Positive means
  // the group owes me; negative means I owe the group.
  const netPosition = myCredit - myRemaining;
  const netIsPositive = netPosition > 0;
  const netIsZero = netPosition === 0;
  const awaitingVerification =
    (summary?.progressing_count || 0) + (summary?.partially_paid_count || 0);

  return (
    <div className="grid gap-3 grid-cols-1 md:grid-cols-3">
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
                      value={Math.abs(netPosition)}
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
          {!netIsZero && (
            <div className="mt-3 flex items-center gap-3 text-xs text-muted-foreground border-t border-border pt-3">
              <span className="flex items-center gap-1 text-destructive">
                <ArrowUpRight className="h-3 w-3" />
                <span className="tabular-nums">{formatVnd(myRemaining)}</span>
              </span>
              <span className="h-3 w-px bg-border" />
              <span className="flex items-center gap-1 text-emerald-600">
                <ArrowDownRight className="h-3 w-3" />
                <span className="tabular-nums">{formatVnd(myCredit)}</span>
              </span>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Pending outgoing (you owe, not yet settled) */}
      <Card className="rounded-xl border border-border bg-card">
        <CardContent className="p-4 md:p-5">
          <div className="flex items-start justify-between gap-3">
            <div className="space-y-1 min-w-0">
              <p className="text-[10px] md:text-xs font-medium uppercase tracking-wider text-muted-foreground">
                {t("finance.summary.pendingOutgoing")}
              </p>
              <p className="text-xl md:text-2xl font-semibold tracking-tight tabular-nums">
                <NumberTicker value={pendingOutgoing} />
              </p>
              <p className="text-xs text-muted-foreground">
                {pendingOutgoing === 0
                  ? t("finance.summary.noOutgoing")
                  : t("finance.summary.outgoingHint")}
              </p>
            </div>
            <div className="h-9 w-9 rounded-lg bg-amber-500/10 text-amber-600 flex items-center justify-center shrink-0">
              <Receipt className="h-4 w-4" />
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Active settlements */}
      <Card className="rounded-xl border border-border bg-card">
        <CardContent className="p-4 md:p-5">
          <div className="flex items-start justify-between gap-3">
            <div className="space-y-1 min-w-0">
              <p className="text-[10px] md:text-xs font-medium uppercase tracking-wider text-muted-foreground">
                {t("finance.summary.activeSettlements")}
              </p>
              <p className="text-xl md:text-2xl font-semibold tracking-tight tabular-nums">
                <NumberTicker value={activeSettlements} />
              </p>
              <p className="text-xs text-muted-foreground">
                {awaitingVerification > 0
                  ? t("finance.summary.awaitingVerificationHint", {
                      count: awaitingVerification,
                    })
                  : t("finance.summary.allCaughtUp")}
              </p>
            </div>
            <div className="h-9 w-9 rounded-lg bg-blue-500/10 text-blue-600 flex items-center justify-center shrink-0">
              <Hourglass className="h-4 w-4" />
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
