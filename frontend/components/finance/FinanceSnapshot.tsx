"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Card, CardContent } from "@/components/cash-out/ui/card";
import { formatVnd, memberApi, reportApi } from "@/lib/api";
import { useLocale } from "@/components/members/context/locale-context";
import { useDataRefresh } from "@/lib/hooks/use-data-refresh";
import { toIntlLocale } from "@/lib/i18n";
import type {
  MonthlyBreakdown,
  ReportSummary,
} from "@/components/dashboard/types/report";
import type { MemberResponse } from "@/components/members/types/member";
import type {
  NetDebtPair,
  SettlementBatchResponse,
} from "@/components/members/types/settlement";
import { summarizePersonalPosition } from "./parts/personal-position";
import { buildMonthlyFlowData } from "./parts/finance-overview-data";
import { FinanceMonthlyFlowChart } from "./parts/FinanceMonthlyFlowChart";

interface FinanceSnapshotProps {
  tenantId: string;
  currentMemberId: string | null;
  pairs: NetDebtPair[] | null;
  batches: SettlementBatchResponse[] | null;
  settlementsFailed?: boolean;
  onRefreshSettlements: () => void;
  onOpenSettle: () => void;
  onOpenExpenses: () => void;
}

interface Snapshot {
  summary: ReportSummary | null;
  monthly: MonthlyBreakdown[] | null;
  members: MemberResponse[] | null;
}

const EMPTY: Snapshot = {
  summary: null,
  monthly: null,
  members: null,
};

interface MoneyRowProps {
  label: string;
  value: string;
  tone?: "destructive" | "accent" | "default";
}

function MoneyRow({ label, value, tone = "default" }: MoneyRowProps) {
  const toneClass =
    tone === "destructive"
      ? "text-destructive"
      : tone === "accent"
        ? "text-accent dark:text-accent"
        : "text-foreground";
  return (
    <div className="flex items-baseline justify-between gap-3">
      <dt className="truncate text-xs text-muted-foreground">{label}</dt>
      <dd className={`shrink-0 text-sm font-semibold tabular-nums ${toneClass}`}>
        {value}
      </dd>
    </div>
  );
}

/**
 * One card for the two questions a member actually asks: "what is mine?" and
 * "how is the group doing?" Everything comes from server aggregates or the
 * full member-scoped debt graph; nothing is summed from a page of rows.
 */
export function FinanceSnapshot({
  tenantId,
  currentMemberId,
  pairs,
  batches,
  settlementsFailed = false,
  onRefreshSettlements,
  onOpenSettle,
  onOpenExpenses,
}: FinanceSnapshotProps) {
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const [data, setData] = useState<Snapshot>(EMPTY);
  const [baseFailed, setBaseFailed] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);

  const refresh = useCallback(() => setRefreshKey((key) => key + 1), []);
  useDataRefresh(refresh);

  // Group aggregates do not depend on who is signed in. Keeping them out of
  // the identity-keyed effect stops the whole card refetching a second time
  // when `/members/me` resolves on mount.
  useEffect(() => {
    let cancelled = false;
    Promise.allSettled([
      reportApi.summary(tenantId),
      reportApi.monthly(tenantId),
      memberApi.listAll(tenantId),
    ]).then((results) => {
      if (cancelled) return;
      const [summary, monthly, members] = results;
      setData({
        summary: summary.status === "fulfilled" ? summary.value : null,
        monthly: monthly.status === "fulfilled" ? monthly.value : null,
        members: members.status === "fulfilled" ? members.value : null,
      });
      setBaseFailed(results.some((result) => result.status === "rejected"));
    });
    return () => {
      cancelled = true;
    };
  }, [tenantId, refreshKey]);

  const failed = baseFailed || settlementsFailed;

  const summaryReady = data.summary !== null;
  const membersReady = data.members !== null;
  // No identity yet means "unknown", not "zero": the helper returns zeros
  // for a null member, which must not be painted as a settled balance.
  const pairsReady = !!currentMemberId && pairs !== null;
  const batchesReady = !!currentMemberId && batches !== null;

  const position = summarizePersonalPosition(
    currentMemberId,
    pairs ?? [],
    batches ?? [],
  );

  const outstandingDebt = useMemo(
    () =>
      (data.members ?? []).reduce(
        (sum, member) => sum + (member.remaining_debt ?? 0),
        0,
      ),
    [data.members],
  );

  const monthlyData = useMemo(
    () => buildMonthlyFlowData(data.monthly ?? [], intlLocale),
    [data.monthly, intlLocale],
  );

  const oweValue = pairsReady ? formatVnd(position.youOwe) : "—";
  const owedValue = pairsReady ? formatVnd(position.youAreOwed) : "—";
  const spentValue = summaryReady ? formatVnd(data.summary!.total_cash_outs) : "—";
  const collectedValue = summaryReady
    ? formatVnd(data.summary!.total_payments)
    : "—";
  const outstandingValue = membersReady
    ? formatVnd(outstandingDebt)
    : "—";
  const pendingCount = data.summary?.pending_cash_outs_count ?? 0;

  return (
    <div className="space-y-3">
      <Card className="rounded-2xl border-border bg-card">
        <CardContent className="space-y-3 p-4 md:p-5">
          <div className="grid gap-4 sm:grid-cols-2 sm:gap-6 sm:divide-x sm:divide-border">
            <section className="min-w-0 sm:pr-4">
              <h2 className="text-xs font-medium text-muted-foreground">
                {t("finance.snapshot.yourMoney")}
              </h2>
              <div className="mt-2 grid grid-cols-2 gap-3">
                <div className="min-w-0">
                  <p className="text-xs text-muted-foreground">
                    {t("finance.summary.youOwe")}
                  </p>
                  <p className="truncate text-lg font-semibold tabular-nums text-destructive">
                    {oweValue}
                  </p>
                </div>
                <div className="min-w-0">
                  <p className="text-xs text-muted-foreground">
                    {t("finance.summary.youAreOwed")}
                  </p>
                  <p className="truncate text-lg font-semibold tabular-nums text-accent">
                    {owedValue}
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={onOpenSettle}
                className="mt-2 text-xs font-medium text-primary hover:underline"
              >
                {t("finance.actions.settle")} →
              </button>
            </section>

            <section className="min-w-0 sm:pl-4">
              <h2 className="text-xs font-medium text-muted-foreground">
                {t("finance.snapshot.groupMoney")}
              </h2>
              <dl className="mt-2 max-w-sm space-y-1.5">
                <MoneyRow
                  label={t("finance.overview.tiles.spend")}
                  value={spentValue}
                />
                <MoneyRow
                  label={t("finance.overview.tiles.collected")}
                  value={collectedValue}
                />
                <MoneyRow
                  label={t("finance.overview.tiles.outstanding")}
                  value={outstandingValue}
                />
              </dl>
            </section>
          </div>

          {failed && (
            <div
              role="status"
              className="flex items-center justify-between gap-3 rounded-lg border border-signal-warning/40 bg-signal-warning/10 px-3 py-2 text-xs"
            >
              <span>{t("finance.snapshot.loadError")}</span>
              <button
                type="button"
                onClick={() => {
                  refresh();
                  onRefreshSettlements();
                }}
                className="shrink-0 font-medium text-primary hover:underline"
              >
                {t("app.error.retry")}
              </button>
            </div>
          )}

          {pendingCount > 0 && (
            <button
              type="button"
              onClick={onOpenExpenses}
              className="flex w-full items-center justify-between gap-3 rounded-lg border border-signal-warning/40 bg-signal-warning/10 px-3 py-2 text-left text-xs hover:border-signal-warning/70"
            >
              <span>
                {t("finance.overview.tiles.pending")}: {pendingCount}
                {summaryReady && (
                  <span className="text-muted-foreground">
                    {" · "}
                    {t("finance.overview.tiles.pendingHint", {
                      amount: formatVnd(
                        data.summary!.pending_cash_outs_amount,
                      ),
                    })}
                  </span>
                )}
              </span>
              <span className="shrink-0 font-medium text-primary">
                {t("finance.snapshot.review")} →
              </span>
            </button>
          )}

          {batchesReady && position.pendingOutgoing > 0 && (
            <button
              type="button"
              onClick={onOpenSettle}
              className="flex w-full items-center justify-between gap-3 rounded-lg border border-border bg-muted/40 px-3 py-2 text-left text-xs hover:border-primary/45"
            >
              <span>
                {t("finance.summary.pendingOutgoing")}:{" "}
                {position.pendingOutgoing}
              </span>
              <span className="shrink-0 font-medium text-primary">
                {t("finance.actions.settle")} →
              </span>
            </button>
          )}
        </CardContent>
      </Card>

      {data.monthly === null ? (
        failed ? null : (
          <div className="h-64 animate-pulse rounded-xl bg-muted/60" />
        )
      ) : (
        <FinanceMonthlyFlowChart
          title={t("finance.overview.flowTitle")}
          help={t("finance.overview.flowHelp")}
          collectedLabel={t("finance.overview.flowCollected")}
          spendLabel={t("finance.overview.flowSpend")}
          emptyLabel={t("finance.overview.flowEmpty")}
          data={monthlyData}
        />
      )}
    </div>
  );
}
