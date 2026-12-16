"use client";

import { useCallback, useEffect, useState } from "react";
import { settlementApi } from "@/lib/api";
import { useDataRefresh } from "@/lib/hooks/use-data-refresh";
import type {
  NetDebtPair,
  SettlementBatchResponse,
} from "@/components/members/types/settlement";

interface SettlementState {
  scope: string | null;
  pairs: NetDebtPair[] | null;
  batches: SettlementBatchResponse[] | null;
  failed: boolean;
}

export interface SettlementTabData {
  pairs: NetDebtPair[] | null;
  batches: SettlementBatchResponse[] | null;
  loading: boolean;
  failed: boolean;
  refresh: () => void;
}

/**
 * One owner for the settlement data shared by the finance snapshot and the
 * Settle tab. Fetching inside SettleTab meant its first visit showed a
 * skeleton and refetched data the snapshot had already loaded, so switching
 * Recurring -> Settle flashed a loader before painting the same balances.
 * Keeping the fetch above both surfaces makes the first tab switch render
 * the ready copy with no duplicate request.
 */
export function useSettlementTabData(
  tenantId: string,
  currentMemberId: string | null,
): SettlementTabData {
  const [refreshKey, setRefreshKey] = useState(0);
  const [state, setState] = useState<SettlementState>({
    scope: null,
    pairs: null,
    batches: null,
    failed: false,
  });
  const refresh = useCallback(() => setRefreshKey((key) => key + 1), []);
  useDataRefresh(refresh);

  const scope = currentMemberId ? `${tenantId}:${currentMemberId}` : null;

  useEffect(() => {
    if (!scope || !currentMemberId) return;
    let cancelled = false;
    Promise.allSettled([
      settlementApi.list(tenantId, undefined, "participant"),
      settlementApi.simplified(tenantId),
    ]).then(([batchesResult, pairsResult]) => {
      if (cancelled) return;
      setState((previous) => {
        const sameScope = previous.scope === scope;
        return {
          scope,
          pairs:
            pairsResult.status === "fulfilled"
              ? pairsResult.value
              : sameScope
                ? previous.pairs
                : null,
          batches:
            batchesResult.status === "fulfilled"
              ? batchesResult.value
              : sameScope
                ? previous.batches
                : null,
          failed:
            batchesResult.status === "rejected" ||
            pairsResult.status === "rejected",
        };
      });
    });
    return () => {
      cancelled = true;
    };
  }, [tenantId, currentMemberId, scope, refreshKey]);

  const ready = scope !== null && state.scope === scope;
  return {
    pairs: ready ? state.pairs : null,
    batches: ready ? state.batches : null,
    loading: scope !== null && !ready,
    failed: ready ? state.failed : false,
    refresh,
  };
}
