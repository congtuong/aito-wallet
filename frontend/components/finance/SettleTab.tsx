"use client";

import { useCurrentTenantMember } from "@/lib/hooks/use-current-tenant-member";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import gsap from "gsap";
import { toast } from "sonner";
import { useLocale } from "@/components/members/context/locale-context";
import { E } from "@/lib/motion/tokens";
import { whenMotionAllowed } from "@/components/motion/when-motion-allowed";
import { memberApi, settlementApi, transferApi } from "@/lib/api";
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
  DebtSummaryResponse,
  NetDebtPair,
  SettlementBatchResponse,
} from "@/components/members/types/settlement";
import type { MemberResponse } from "@/components/members/types/member";

interface SettleTabProps {
  tenantId: string;
}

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
export function SettleTab({ tenantId }: SettleTabProps) {
  const { t } = useLocale();
  const containerRef = useRef<HTMLDivElement>(null);

  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [summary, setSummary] = useState<DebtSummaryResponse | null>(null);
  const [summaryKey, setSummaryKey] = useState(0);

  const [debtPairs, setDebtPairs] = useState<DebtPair[]>([]);
  const [simplifiedDebts, setSimplifiedDebts] = useState<NetDebtPair[]>([]);
  const [settlementBatches, setSettlementBatches] = useState<
    SettlementBatchResponse[]
  >([]);

  const [settlementTarget, setSettlementTarget] = useState<DebtPair | null>(
    null,
  );
  const [isSettlementModalOpen, setIsSettlementModalOpen] = useState(false);
  const [viewBatch, setViewBatch] = useState<SettlementBatchResponse | null>(
    null,
  );
  const [isViewBatchModalOpen, setIsViewBatchModalOpen] = useState(false);
  const [isBulkCreating, setIsBulkCreating] = useState(false);

  const refreshSummary = useCallback(() => setSummaryKey((k) => k + 1), []);

  useEffect(() => {
    let cancelled = false;
    transferApi
      .debtSummary(tenantId)
      .then((data) => {
        if (!cancelled) setSummary(data);
      })
      .catch((error: unknown) => {
        if (!cancelled) console.error(error);
      });
    return () => {
      cancelled = true;
    };
  }, [tenantId, summaryKey]);

  useEffect(() => {
    memberApi
      .listAll(tenantId)
      .then((res) => setMembers(res))
      .catch((err) => console.error(err));
  }, [tenantId]);

  const currentMember = useCurrentTenantMember(tenantId);

  const refreshDebtPairs = useCallback(() => {
    settlementApi
      .debtPairs(tenantId)
      .then((data) => setDebtPairs(data))
      .catch(() => {});
  }, [tenantId]);

  const refreshSettlementBatches = useCallback(() => {
    settlementApi
      .list(tenantId, undefined, "participant")
      .then((data) => setSettlementBatches(data))
      .catch(() => {});
  }, [tenantId]);

  const refreshSimplifiedDebts = useCallback(() => {
    settlementApi
      .simplified(tenantId)
      .then((data) => setSimplifiedDebts(data))
      .catch(() => {});
  }, [tenantId]);

  useEffect(() => {
    if (currentMember) {
      refreshDebtPairs();
      refreshSettlementBatches();
      refreshSimplifiedDebts();
    }
  }, [currentMember, refreshDebtPairs, refreshSettlementBatches, refreshSimplifiedDebts]);

  // Panel 1 (BẠN NỢ): debt pairs — aggregated per counterparty, what currentMember owes.
  const owedByYou = debtPairs;
  const owedByYouTotal = useMemo(
    () => owedByYou.reduce((acc, p) => acc + p.remaining_amount, 0),
    [owedByYou],
  );

  // Panel 2 (ĐƯỢC NHẬN): simplified debts where currentMember is the recipient —
  // these are the net amounts other members owe them after accounting.
  const owedToYou = useMemo(
    () => simplifiedDebts.filter((p) => p.to_member_id === currentMember?.id),
    [simplifiedDebts, currentMember?.id],
  );
  const owedToYouTotal = useMemo(
    () => owedToYou.reduce((acc, p) => acc + p.net_amount, 0),
    [owedToYou],
  );

  // Batches split into active vs completed for the bottom row.
  const [batchFilter, setBatchFilter] = useState<SettleBatchFilter>("active");
  const filteredBatches = useMemo(() => {
    return settlementBatches.filter((b) =>
      batchFilter === "active" ? b.status === "pending" : b.status !== "pending",
    );
  }, [settlementBatches, batchFilter]);
  const activeCount = useMemo(
    () => settlementBatches.filter((b) => b.status === "pending").length,
    [settlementBatches],
  );
  const doneCount = settlementBatches.length - activeCount;

  const handleBulkCreate = async (scope: "self" | "tenant") => {
    setIsBulkCreating(true);
    try {
      const batches = await settlementApi.bulkCreate(tenantId, { scope });
      toast.success(bulkCreateSuccessMessage(scope, t));
      if (batches.length > 0) {
        refreshSettlementBatches();
        refreshSimplifiedDebts();
        refreshDebtPairs();
      }
    } catch (error) {
      console.error(error);
      toast.error(t("settlement.bulkCreateFailed"));
    } finally {
      setIsBulkCreating(false);
    }
  };

  const hasAnimated = useRef(false);
  useEffect(() => whenMotionAllowed(() => {
    if (hasAnimated.current || !currentMember) return;
    if (!containerRef.current) return;
    hasAnimated.current = true;
    const ctx = gsap.context(() => {
      gsap.from(".animate-summary", {
        y: 20,
        opacity: 0,
        duration: 0.6,
        ease: E.expo,
      });
      gsap.from(".animate-panel", {
        y: 20,
        opacity: 0,
        duration: 0.6,
        delay: 0.15,
        ease: E.expo,
      });
      gsap.from(".animate-batches", {
        y: 20,
        opacity: 0,
        duration: 0.6,
        delay: 0.3,
        ease: E.expo,
      });
    }, containerRef);
    return () => ctx.revert();
  }), [currentMember]);

  const resolveName = (id: string) => resolveMemberName(members, id, t);

  const owedByYouItems: SettleDebtPanelItem[] = owedByYou.map((p) => ({
    key: p.to_member_id,
    name: p.to_member_name,
    meta:
      p.transfer_count === 1
        ? t("debts.settleAll.transferOne")
        : t("debts.settleAll.transfers", { count: p.transfer_count }),
    amount: p.remaining_amount,
    primaryLabel: t("debts.settleAll.settleBtn"),
    onPrimary: () => {
      // The debt-pairs API is caller-relative and omits from_member_id.
      // Fill it in so the QR modal knows this caller is the debtor and
      // renders the "Mark Fully Paid" action.
      setSettlementTarget({
        ...p,
        from_member_id: p.from_member_id ?? currentMember?.id ?? null,
      });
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
      // Build a synthetic DebtPair so the existing modal can render.
      setSettlementTarget({
        from_member_id: p.from_member_id,
        to_member_id: p.to_member_id,
        to_member_name: p.from_member_name,
        total_amount: p.net_amount,
        paid_amount: 0,
        remaining_amount: p.net_amount,
        transfer_count: 1,
      });
      setIsSettlementModalOpen(true);
    },
  }));

  const handleSettlementSuccess = () => {
    refreshSettlementBatches();
    refreshDebtPairs();
    refreshSimplifiedDebts();
    // The metric strip reads the cached debt summary; without this it kept
    // showing the debt the user just paid (and inviting another payment).
    refreshSummary();
  };

  return (
    <div ref={containerRef} className="space-y-4">
      <SettleTabHeader
        t={t}
        title={t("settle.title")}
        subtitle={t("settle.subtitle")}
        hasDebts={simplifiedDebts.length > 0}
        hasCurrentMember={!!currentMember}
        role={currentMember?.role}
        isBulkCreating={isBulkCreating}
        onSettleMine={() => handleBulkCreate("self")}
        onSettleTenant={() => handleBulkCreate("tenant")}
      />

      {/* Side-by-side panels */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Panel 1: BẠN NỚ */}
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

      {/* Metric strip — kept compact, not as the focus */}
      <SettleMetricStrip
        t={t}
        remainingDebt={summary?.my_remaining_amount}
        credit={summary?.my_credit}
        progressingCount={summary?.progressing_count}
        partiallyPaidCount={summary?.partially_paid_count}
      />

      {/* Active / Done batches */}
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
