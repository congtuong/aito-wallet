"use client";
import { useEffect, useState, useCallback } from "react";
import {
  tenantApi,
  memberApi,
  cashOutApi,
  transferApi,
  reportApi,
  recurringApi,
} from "@/lib/api";
import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import type { DebtSummaryResponse } from "@/components/members/types/settlement";
import type { MemberResponse } from "@/components/members/types/member";
import { useCurrentTenantMember } from "@/lib/hooks/use-current-tenant-member";
import type { RecurringCashOutResponse } from "@/components/finance/types/recurring";
import type { ReportSummary } from "@/components/dashboard/types/report";
import type { TenantResponse } from "@/components/settings/types/tenant";
import type { TransferResponse } from "@/components/transactions/types/transfer";
import { useDataRefresh } from "@/lib/hooks/use-data-refresh";

// Aggregated data needed by dashboard + finance + members pages.
// Wraps the original 9-call Promise.allSettled so consumers can use a single hook.
// Every call goes through ``lib/api/http``, the single HTTP transport: it
// attaches the token, retries once after a refresh, and unwraps the API
// envelope. A raw ``fetch`` here would bypass all three.
export interface TenantDashboardData {
  tenant: TenantResponse | null;
  members: MemberResponse[];
  recentCashOuts: CashOutResponse[];
  chartCashOuts: CashOutResponse[];
  pendingTransfers: TransferResponse[];
  allTransfers: TransferResponse[];
  reportSummary: ReportSummary | null;
  debtSummary: DebtSummaryResponse | null;
  upcomingRecurring: RecurringCashOutResponse[];
  isLoading: boolean;
  refresh: () => void;
}

export function useTenantDashboardData(tenantId: string | undefined): TenantDashboardData {
  const [tenant, setTenant] = useState<TenantResponse | null>(null);
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [recentCashOuts, setRecentCashOuts] = useState<CashOutResponse[]>([]);
  const [chartCashOuts, setChartCashOuts] = useState<CashOutResponse[]>([]);
  const [pendingTransfers, setPendingTransfers] = useState<TransferResponse[]>([]);
  const [allTransfers, setAllTransfers] = useState<TransferResponse[]>([]);
  const [reportSummary, setReportSummary] = useState<ReportSummary | null>(null);
  const [debtSummary, setDebtSummary] = useState<DebtSummaryResponse | null>(null);
  const [upcomingRecurring, setUpcomingRecurring] = useState<RecurringCashOutResponse[]>([]);
  const [isLoading, setIsLoading] = useState(() => !!tenantId);
  const [refreshTick, setRefreshTick] = useState(0);

  const refresh = useCallback(() => setRefreshTick((n) => n + 1), []);

  // A quick action in the app shell is outside this hook's page; refetch the
  // dashboard aggregates when one lands.
  useDataRefresh(refresh);

  useEffect(() => {
    if (!tenantId) return;
    let cancelled = false;
    setIsLoading(true); // eslint-disable-line react-hooks/set-state-in-effect
    // isLoading flips false in the .then below.

    Promise.allSettled([
      tenantApi.get(tenantId),
      memberApi.listAll(tenantId),
      cashOutApi.list(tenantId, { page: 1, page_size: 5 }),
      cashOutApi.list(tenantId, { page: 1, page_size: 100 }),
      transferApi.list(tenantId, 1, 100, "progressing"),
      transferApi.list(tenantId, 1, 100),
      reportApi.summary(tenantId),
      transferApi
        .debtSummary(tenantId)
        .catch(() => null as unknown as DebtSummaryResponse),
      recurringApi.list(tenantId, 1, 5).catch(
        () => ({ items: [] }) as unknown as { items: RecurringCashOutResponse[] },
      ),
    ]).then(
      ([
        tenantResult,
        membersResult,
        cashOutsResult,
        cashOutsChartResult,
        transfersResult,
        transfersAllResult,
        reportResult,
        debtResult,
        recurringResult,
      ]) => {
        if (cancelled) return;

        if (tenantResult.status === "fulfilled" && tenantResult.value) {
          setTenant(tenantResult.value);
        }
        if (membersResult.status === "fulfilled" && membersResult.value) {
          setMembers(membersResult.value);
        }
        if (cashOutsResult.status === "fulfilled" && cashOutsResult.value) {
          setRecentCashOuts(cashOutsResult.value.items);
        }
        if (cashOutsChartResult.status === "fulfilled" && cashOutsChartResult.value) {
          setChartCashOuts(cashOutsChartResult.value.items);
        }
        if (transfersResult.status === "fulfilled" && transfersResult.value) {
          setPendingTransfers(transfersResult.value.items);
        }
        if (transfersAllResult.status === "fulfilled" && transfersAllResult.value) {
          setAllTransfers(transfersAllResult.value.items);
        }
        if (reportResult.status === "fulfilled" && reportResult.value) {
          setReportSummary(reportResult.value);
        }
        if (debtResult.status === "fulfilled" && debtResult.value) {
          setDebtSummary(debtResult.value as DebtSummaryResponse);
        }
        if (recurringResult.status === "fulfilled" && recurringResult.value) {
          const items = (recurringResult.value as { items: RecurringCashOutResponse[] })
            .items;
          setUpcomingRecurring(
            items
              .filter((r) => r.is_active && r.next_run)
              .sort(
                (a, b) =>
                  new Date(a.next_run ?? 0).getTime() -
                  new Date(b.next_run ?? 0).getTime(),
              )
              .slice(0, 3),
          );
        }
        setIsLoading(false);
      },
    );

    return () => {
      cancelled = true;
    };
  }, [tenantId, refreshTick]);

  return {
    tenant,
    members,
    recentCashOuts,
    chartCashOuts,
    pendingTransfers,
    allTransfers,
    reportSummary,
    debtSummary,
    upcomingRecurring,
    isLoading,
    refresh,
  };
}
