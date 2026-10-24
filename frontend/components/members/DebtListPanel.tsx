"use client";

import { useEffect, useState } from "react";
import { SidePanel } from "@/components/members/ui/side-panel";
import { settlementApi } from "@/components/members/api/settlement";
import type { AllPairsResponse, DebtPair } from "@/components/members/types/settlement";
import { useLocale } from "@/components/members/context/locale-context";
import { useDelayedUnmount } from "@/components/events/hooks/use-delayed-unmount";
import { toast } from "sonner";
import { DebtSummaryHeader } from "./parts/DebtSummaryHeader";
import { DebtPanelContent } from "./parts/DebtPanelContent";
import { DebtSettleModal } from "./parts/DebtSettleModal";

interface DebtListPanelProps {
  tenantId: string;
  memberId: string | null;
  memberName?: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

type Translate = (
  key: string,
  vars?: Record<string, string | number>,
) => string;

/** Translated string with a literal fallback when the key is missing. */
function text(
  t: Translate,
  key: string,
  fallback: string,
  vars?: Record<string, string | number>,
): string {
  return t(key, vars) || fallback;
}

// Slide-over listing every debt pair this member is involved in.
// Settling opens a QR modal; on success the list is refetched.
export function DebtListPanel({
  tenantId,
  memberId,
  memberName,
  open,
  onOpenChange,
}: DebtListPanelProps) {
  const { t } = useLocale();
  const [data, setData] = useState<AllPairsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // QR modal: open while `settlePair` is non-null; closing clears it.
  const [settlePair, setSettlePair] = useState<DebtPair | null>(null);

  const fetchData = async (id: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await settlementApi.allPairs(tenantId, id);
      setData(res);
    } catch (err: unknown) {
      const message =
        (err as { message?: string })?.message || "Failed to load debts";
      setError(message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!open || !memberId) {
      setData(null);
      setError(null);
      return;
    }
    fetchData(memberId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, tenantId, memberId]);

  // Defer unmount so SidePanel can play its close animation.
  const keepMounted = useDelayedUnmount(open);
  if (!keepMounted) return null;

  const totalOwed = data?.owed.reduce((sum, p) => sum + p.remaining_amount, 0) ?? 0;
  const totalOwedBy = data?.owed_by.reduce((sum, p) => sum + p.remaining_amount, 0) ?? 0;
  const net = totalOwedBy - totalOwed;

  const handleSettle = (pair: DebtPair) => {
    setSettlePair(pair);
  };

  const handleSettleSuccess = () => {
    setSettlePair(null);
    toast.success(text(t, "debts.settleSuccess", "Settlement recorded"));
    if (memberId) fetchData(memberId);
  };

  const handleSettleAll = async () => {
    // Bulk-create settlement batches for every "I owe" pair. scope=self groups
    // this member's outstanding debts; backend returns QR responses per pair.
    if (!data || data.owed.length === 0) return;
    if (
      !confirm(
        text(
          t,
          "debts.confirmSettleAll",
          "Create a settlement batch covering all your outstanding debts?",
        ),
      )
    ) {
      return;
    }
    try {
      const results = await settlementApi.bulkCreate(tenantId, { scope: "self" });
      toast.success(
        text(
          t,
          "debts.bulkSettleCreated",
          `Created ${results.length} settlement batch(es)`,
          { count: results.length },
        ),
      );
      if (memberId) fetchData(memberId);
    } catch (err) {
      console.error(err);
      toast.error(
        (err as { message?: string })?.message ||
          text(t, "debts.bulkSettleFailed", "Failed to create batch"),
      );
    }
  };

  return (
    <>
      <SidePanel
        open={open}
        onClose={() => onOpenChange(false)}
        ariaLabel={text(t, "debts.panelTitle", "Debt pairs")}
      >
        <DebtSummaryHeader
          t={t}
          memberName={memberName}
          totalOwed={totalOwed}
          totalOwedBy={totalOwedBy}
          net={net}
          showSummary={!loading && data !== null}
        />

        <div className="flex-1 overflow-y-auto p-6 space-y-6 custom-scrollbar">
          <DebtPanelContent
            t={t}
            loading={loading}
            error={error}
            data={data}
            onSettle={handleSettle}
            onSettleAll={handleSettleAll}
          />
        </div>
      </SidePanel>

      <DebtSettleModal
        tenantId={tenantId}
        settlePair={settlePair}
        memberId={memberId}
        onSuccess={handleSettleSuccess}
        onClose={() => setSettlePair(null)}
      />
    </>
  );
}

export default DebtListPanel;
