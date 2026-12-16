"use client";

import { useMemo, useState } from "react";
import { toast } from "sonner";
import { useLocale } from "@/components/members/context/locale-context";
import { settlementApi } from "@/lib/api";
import {
  SettleBatchList,
  type SettleBatchFilter,
} from "./parts/SettleBatchList";
import { SettleDebtPanel, type SettleDebtPanelItem } from "./parts/SettleDebtPanel";
import { SettleTabHeader } from "./parts/SettleTabHeader";
import { SettleMetricStrip } from "./parts/SettleMetricStrip";
import { SettleSettlementDialog } from "./parts/SettleSettlementDialog";
import type {
  DebtPair,
  NetDebtPair,
  SettlementBatchResponse,
} from "@/components/members/types/settlement";
import type { MemberResponse } from "@/components/members/types/member";

interface SettleTabProps {
  tenantId: string;
  /** Roster fetched by the finance page; avoids a duplicate listAll call. */
  members: MemberResponse[];
  /** Current member fetched by the finance page; avoids a duplicate me/getById chain. */
  currentMember: MemberResponse | null;
  /** Shared settlement data owned by the finance page, ready before first tab visit. */
  pairs: NetDebtPair[] | null;
  batches: SettlementBatchResponse[] | null;
  loading?: boolean;
  failed?: boolean;
  onRefreshSettlements: () => void;
}

const EMPTY_PAIRS: NetDebtPair[] = [];
const EMPTY_BATCHES: SettlementBatchResponse[] = [];

function resolveMemberName(
  members: MemberResponse[],
  id: string,
  t: (key: string) => string,
): string {
  return members.find((m) => m.id === id)?.name || t("debts.unknown");
}

function bulkCreateSuccessMessage(
  scope: "self" | "tenant",
  t: (key: string) => string,
): string {
  return scope === "self"
    ? t("settlement.bulkCreateSelfSuccess")
    : t("settlement.bulkCreateTenantSuccess");
}

// Settle tab — three stories side-by-side:
//   1. Metrics strip at top
//   2. Two equal panels: "Bạn nợ" (what you owe) / "Được nhận" (what's owed to you)
//   3. Active + completed settlement batches below
//
// Each panel is one screenful max; primary action lives in its own panel
// header so the user always knows what to do next.
export function SettleTab({
  tenantId,
  members,
  currentMember,
  pairs: simplifiedDebts,
  batches: settlementBatches,
  loading = false,
  failed = false,
  onRefreshSettlements,
}: SettleTabProps) {
  const { t } = useLocale();

  const [settlementTarget, setSettlementTarget] = useState<DebtPair | null>(
    null,
  );
  const [isSettlementModalOpen, setIsSettlementModalOpen] = useState(false);
  const [viewBatch, setViewBatch] = useState<SettlementBatchResponse | null>(
    null,
  );
  const [isViewBatchModalOpen, setIsViewBatchModalOpen] = useState(false);
  const [isBulkCreating, setIsBulkCreating] = useState(false);

  const showLoading = loading;
  const pairsReady = simplifiedDebts !== null;
  const batchesReady = settlementBatches !== null;
  const debtPairs = simplifiedDebts ?? EMPTY_PAIRS;
  const batchRows = settlementBatches ?? EMPTY_BATCHES;

  // Both panels read the same pairwise net result. Showing gross transfers on
  // one side would say "you owe B 20k" while the other says "B owes you 40k"
  // for the same pair — the two debts cancel and only the net is payable.
  const owedByYou = useMemo(
    () => debtPairs.filter((p) => p.from_member_id === currentMember?.id),
    [debtPairs, currentMember?.id],
  );
  const owedByYouTotal = useMemo(
    () => owedByYou.reduce((acc, p) => acc + p.net_amount, 0),
    [owedByYou],
  );

  const owedToYou = useMemo(
    () => debtPairs.filter((p) => p.to_member_id === currentMember?.id),
    [debtPairs, currentMember?.id],
  );
  const owedToYouTotal = useMemo(
    () => owedToYou.reduce((acc, p) => acc + p.net_amount, 0),
    [owedToYou],
  );

  // Batches split into active vs completed for the bottom row.
  const [batchFilter, setBatchFilter] = useState<SettleBatchFilter>("active");
  const filteredBatches = useMemo(() => {
    return batchRows.filter((b) =>
      batchFilter === "active" ? b.status === "pending" : b.status !== "pending",
    );
  }, [batchRows, batchFilter]);
  const activeCount = useMemo(
    () => batchRows.filter((b) => b.status === "pending").length,
    [batchRows],
  );
  const doneCount = batchRows.length - activeCount;

  const handleBulkCreate = async (scope: "self" | "tenant") => {
    setIsBulkCreating(true);
    try {
      const batches = await settlementApi.bulkCreate(tenantId, { scope });
      toast.success(bulkCreateSuccessMessage(scope, t));
      if (batches.length > 0) {
        onRefreshSettlements();
      }
    } catch (error) {
      console.error(error);
      toast.error(t("settlement.bulkCreateFailed"));
    } finally {
      setIsBulkCreating(false);
    }
  };

  const resolveName = (id: string) => resolveMemberName(members, id, t);

  const targetFromNet = (p: NetDebtPair): DebtPair => ({
    from_member_id: p.from_member_id,
    to_member_id: p.to_member_id,
    to_member_name: p.to_member_name,
    total_amount: p.net_amount,
    paid_amount: 0,
    remaining_amount: p.net_amount,
    transfer_count: 1,
  });

  const owedByYouItems: SettleDebtPanelItem[] = owedByYou.map((p) => ({
    key: p.to_member_id,
    name: p.to_member_name,
    meta: t("settle.panel.netDebt"),
    amount: p.net_amount,
    primaryLabel: t("debts.settleAll.settleBtn"),
    onPrimary: () => {
      setSettlementTarget(targetFromNet(p));
      setIsSettlementModalOpen(true);
    },
  }));

  const owedToYouItems: SettleDebtPanelItem[] = owedToYou.map((p) => ({
    key: p.from_member_id,
    name: p.from_member_name,
    meta: t("settle.panel.netDebt"),
    amount: p.net_amount,
    primaryLabel: t("debts.simplified.settleBtn"),
    onPrimary: () => {
      setSettlementTarget(targetFromNet(p));
      setIsSettlementModalOpen(true);
    },
  }));

  const handleSettlementSuccess = () => {
    onRefreshSettlements();
  };

  return (
    <div className="space-y-4 animate-page-in">
      <SettleTabHeader
        t={t}
        title={t("settle.title")}
        subtitle={t("settle.subtitle")}
        hasDebts={pairsReady && debtPairs.length > 0}
        hasCurrentMember={!!currentMember}
        role={currentMember?.role}
        isBulkCreating={isBulkCreating}
        onSettleMine={() => handleBulkCreate("self")}
        onSettleTenant={() => handleBulkCreate("tenant")}
      />

      {showLoading ? (
        <div className="space-y-4" aria-busy="true">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="h-64 animate-pulse rounded-xl bg-muted/60" />
            <div className="h-64 animate-pulse rounded-xl bg-muted/60" />
          </div>
          <div className="h-24 animate-pulse rounded-xl bg-muted/60" />
          <div className="h-48 animate-pulse rounded-xl bg-muted/60" />
        </div>
      ) : (
        <>
          {failed && (
            <div
              role="alert"
              className="flex items-center justify-between gap-3 rounded-lg border border-signal-warning/40 bg-signal-warning/10 px-3 py-2 text-xs"
            >
              <span>{t("settle.loadError")}</span>
              <button
                type="button"
                onClick={onRefreshSettlements}
                className="shrink-0 font-medium text-primary hover:underline"
              >
                {t("app.error.retry")}
              </button>
            </div>
          )}

          {/* Side-by-side panels */}
          {pairsReady ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {/* Panel 1: BẠN NỢ */}
              <SettleDebtPanel
                title={t("settle.panel.youOwe")}
                subtitle={t("settle.panel.youOweSubtitle")}
                tone="destructive"
                total={owedByYouTotal}
                emptyTitle={t("settle.panel.youOweEmpty")}
                emptyBody={t("settle.panel.youOweEmptyBody")}
                items={owedByYouItems}
              />

              {/* Panel 2: ĐƯỢC NHẬN */}
              <SettleDebtPanel
                title={t("settle.panel.owedToYou")}
                subtitle={t("settle.panel.owedToYouSubtitle")}
                tone="emerald"
                total={owedToYouTotal}
                emptyTitle={t("settle.panel.owedToYouEmpty")}
                emptyBody={t("settle.panel.owedToYouEmptyBody")}
                items={owedToYouItems}
              />
            </div>
          ) : (
            <div
              role="status"
              className="rounded-xl border border-border bg-card p-6 text-sm text-muted-foreground"
            >
              {t("settle.balancesUnavailable")}
            </div>
          )}

          {/* Metric strip — kept compact, not as the focus */}
          {pairsReady && batchesReady && (
            <SettleMetricStrip
              t={t}
              remainingDebt={owedByYouTotal}
              credit={owedToYouTotal}
              openBatches={activeCount}
            />
          )}

          {/* Active / Done batches */}
          {batchesReady ? (
            <SettleBatchList
              t={t}
              batches={filteredBatches}
              filter={batchFilter}
              activeCount={activeCount}
              doneCount={doneCount}
              resolveMemberName={resolveName}
              onFilterChange={setBatchFilter}
              onViewBatch={(batch) => {
                setViewBatch(batch);
                setIsViewBatchModalOpen(true);
              }}
            />
          ) : (
            <div
              role="status"
              className="rounded-xl border border-border bg-card p-6 text-sm text-muted-foreground"
            >
              {t("settle.batchesUnavailable")}
            </div>
          )}
        </>
      )}

      {/* Modals */}
      <SettleSettlementDialog
        t={t}
        open={isSettlementModalOpen}
        onOpenChange={setIsSettlementModalOpen}
        tenantId={tenantId}
        target={settlementTarget}
        currentMember={currentMember}
        onClose={() => setSettlementTarget(null)}
        onSuccess={handleSettlementSuccess}
      />
      <SettleSettlementDialog
        t={t}
        open={isViewBatchModalOpen}
        onOpenChange={setIsViewBatchModalOpen}
        tenantId={tenantId}
        batch={viewBatch}
        members={members}
        currentMember={currentMember}
        onClose={() => setViewBatch(null)}
        onSuccess={handleSettlementSuccess}
      />
    </div>
  );
}
