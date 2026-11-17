"use client";

import { useEffect, useState } from "react";
import { settlementApi, transferApi } from "@/lib/api";
import { useLocale } from "@/components/members/context/locale-context";
import { memberNetPosition } from "@/components/members/helpers/net-position";
import { FinanceActiveSettlementsCard } from "./parts/FinanceActiveSettlementsCard";
import { FinanceNetPositionCard } from "./parts/FinanceNetPositionCard";
import { FinancePendingOutgoingCard } from "./parts/FinancePendingOutgoingCard";
import type { DebtSummaryResponse, SettlementBatchResponse } from "@/components/members/types/settlement";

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
  // `credit` is already net of outstanding debt. The two fields describe the
  // positive and negative sides of one signed position, not additive buckets.
  const netPosition = memberNetPosition({
    credit: myCredit,
    remaining_debt: myRemaining,
  });
  const awaitingVerification =
    (summary?.progressing_count || 0) + (summary?.partially_paid_count || 0);

  return (
    <div className="grid gap-3 grid-cols-1 md:grid-cols-3">
      <FinanceNetPositionCard
        t={t}
        netPosition={netPosition}
        remaining={myRemaining}
        credit={myCredit}
      />
      <FinancePendingOutgoingCard t={t} pendingOutgoing={pendingOutgoing} />
      <FinanceActiveSettlementsCard
        t={t}
        activeSettlements={activeSettlements}
        awaitingVerification={awaitingVerification}
      />
    </div>
  );
}
