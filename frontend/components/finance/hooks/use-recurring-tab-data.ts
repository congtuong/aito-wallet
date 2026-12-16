"use client";

import { useCallback, useEffect, useState } from "react";
import { recurringApi } from "@/lib/api";
import { useDataRefresh } from "@/lib/hooks/use-data-refresh";
import type { RecurringCashOutResponse } from "@/components/finance/types/recurring";
import {
  usePaginatedData,
  type UsePaginatedDataReturn,
} from "./use-paginated-data";

export interface RecurringCounts {
  total: number;
  active: number;
}

export interface RecurringTabData {
  recurring: UsePaginatedDataReturn<RecurringCashOutResponse>;
  counts: RecurringCounts;
  refreshCounts: () => void;
}

/**
 * Owns the Recurring list + total counts above the tab panel. Fetching inside
 * RecurringTab made its first visit mount a spinner and start three API
 * requests; keeping the queries at FinancePage mount means the first switch
 * paints the already-loaded rows, while later switches reuse the mounted tab.
 */
export function useRecurringTabData(tenantId: string): RecurringTabData {
  const recurring = usePaginatedData<RecurringCashOutResponse>({
    fetcher: useCallback(
      (page, pageSize) => recurringApi.list(tenantId, page, pageSize),
      [tenantId],
    ),
    deps: [tenantId],
  });

  const [counts, setCounts] = useState<RecurringCounts>({
    total: 0,
    active: 0,
  });
  const refreshCounts = useCallback(() => {
    Promise.all([
      recurringApi.list(tenantId, 1, 1),
      recurringApi.list(tenantId, 1, 1, { is_active: true }),
    ])
      .then(([all, active]) =>
        setCounts({ total: all.total, active: active.total }),
      )
      .catch(() => {});
  }, [tenantId]);

  useEffect(() => {
    refreshCounts();
  }, [refreshCounts]);
  useDataRefresh(refreshCounts);

  return { recurring, counts, refreshCounts };
}
