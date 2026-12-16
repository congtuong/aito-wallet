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
import {
  GET_CACHE_TTL_MS,
  getAccessToken,
  getRequestCacheEpoch,
} from "@/lib/api/http";
import { useAccessToken } from "@/lib/hooks/use-access-token";
import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import type { DebtSummaryResponse } from "@/components/members/types/settlement";
import type { MemberResponse } from "@/components/members/types/member";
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

type DashboardSnapshot = Omit<TenantDashboardData, "isLoading" | "refresh">;

interface CachedDashboard {
  snapshot: DashboardSnapshot;
  expiresAt: number;
  epoch: number;
}

// Warm start across page navigations. Constraints mirror the transport GET
// cache: any write bumps the epoch, the snapshot expires after the same short
// window, and entries are scoped to the access token so a different caller
// never paints the previous session's financial figures.
const dashboardCache = new Map<string, CachedDashboard>();

function readFreshDashboard(
  tenantId: string | undefined,
  token: string | null,
): DashboardSnapshot | undefined {
  if (!tenantId || typeof window === "undefined") return undefined;
  const key = `${tenantId}\u0000${token ?? ""}`;
  const entry = dashboardCache.get(key);
  if (!entry) return undefined;
  if (entry.expiresAt <= Date.now() || entry.epoch !== getRequestCacheEpoch()) {
    dashboardCache.delete(key);
    return undefined;
  }
  return entry.snapshot;
}

export function useTenantDashboardData(tenantId: string | undefined): TenantDashboardData {
  const accessToken = useAccessToken();
  const [initial] = useState(() => readFreshDashboard(tenantId, accessToken));
  const cached = initial;
  const [tenant, setTenant] = useState<TenantResponse | null>(cached?.tenant ?? null);
  const [members, setMembers] = useState<MemberResponse[]>(cached?.members ?? []);
  const [recentCashOuts, setRecentCashOuts] = useState<CashOutResponse[]>(cached?.recentCashOuts ?? []);
  const [chartCashOuts, setChartCashOuts] = useState<CashOutResponse[]>(cached?.chartCashOuts ?? []);
  const [pendingTransfers, setPendingTransfers] = useState<TransferResponse[]>(cached?.pendingTransfers ?? []);
  const [allTransfers, setAllTransfers] = useState<TransferResponse[]>(cached?.allTransfers ?? []);
  const [reportSummary, setReportSummary] = useState<ReportSummary | null>(cached?.reportSummary ?? null);
  const [debtSummary, setDebtSummary] = useState<DebtSummaryResponse | null>(cached?.debtSummary ?? null);
  const [upcomingRecurring, setUpcomingRecurring] = useState<RecurringCashOutResponse[]>(
    cached?.upcomingRecurring ?? [],
  );
  const [loadedSession, setLoadedSession] = useState<{
    tenantId: string;
    token: string | null;
  } | null>(() => (cached && tenantId ? { tenantId, token: accessToken } : null));
  const [refreshTick, setRefreshTick] = useState(0);

  const refresh = useCallback(() => setRefreshTick((n) => n + 1), []);

  // A quick action in the app shell is outside this hook's page; refetch the
  // dashboard aggregates when one lands.
  useDataRefresh(refresh);

  useEffect(() => {
    if (!tenantId) return;
    let cancelled = false;
    const startToken = getAccessToken();
    const startKey = `${tenantId}\u0000${startToken ?? ""}`;
    const startEpoch = getRequestCacheEpoch();
    const fallback = dashboardCache.get(startKey)?.snapshot;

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
        (): { items: RecurringCashOutResponse[] } => ({ items: [] }),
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
        if (cancelled || getAccessToken() !== startToken) return;

        const resolvedUpcomingRecurring =
          recurringResult.status === "fulfilled"
            ? (recurringResult.value.items ?? [])
                .filter((r) => r.is_active && r.next_run)
                .sort(
                  (a, b) =>
                    new Date(a.next_run ?? 0).getTime() -
                    new Date(b.next_run ?? 0).getTime(),
                )
                .slice(0, 3)
            : fallback?.upcomingRecurring ?? [];

        const snapshot: DashboardSnapshot = {
          tenant:
            tenantResult.status === "fulfilled" && tenantResult.value
              ? tenantResult.value
              : fallback?.tenant ?? null,
          members:
            membersResult.status === "fulfilled" && membersResult.value
              ? membersResult.value
              : fallback?.members ?? [],
          recentCashOuts:
            cashOutsResult.status === "fulfilled" && cashOutsResult.value
              ? cashOutsResult.value.items
              : fallback?.recentCashOuts ?? [],
          chartCashOuts:
            cashOutsChartResult.status === "fulfilled" && cashOutsChartResult.value
              ? cashOutsChartResult.value.items
              : fallback?.chartCashOuts ?? [],
          pendingTransfers:
            transfersResult.status === "fulfilled" && transfersResult.value
              ? transfersResult.value.items
              : fallback?.pendingTransfers ?? [],
          allTransfers:
            transfersAllResult.status === "fulfilled" && transfersAllResult.value
              ? transfersAllResult.value.items
              : fallback?.allTransfers ?? [],
          reportSummary:
            reportResult.status === "fulfilled" && reportResult.value
              ? reportResult.value
              : fallback?.reportSummary ?? null,
          debtSummary:
            debtResult.status === "fulfilled" && debtResult.value
              ? (debtResult.value as DebtSummaryResponse)
              : fallback?.debtSummary ?? null,
          upcomingRecurring: resolvedUpcomingRecurring,
        };

        const epochStillValid = startEpoch === getRequestCacheEpoch();
        const existing = dashboardCache.get(startKey);
        const unchanged =
          !!fallback &&
          !!existing &&
          epochStillValid &&
          existing.epoch === startEpoch &&
          JSON.stringify(snapshot) === JSON.stringify(fallback);

        if (unchanged && existing) {
          // The transport answered from its GET cache: keep the original
          // expiry instead of sliding the freshness window on every mount.
          if (existing.expiresAt <= Date.now()) {
            dashboardCache.set(startKey, {
              ...existing,
              expiresAt: Date.now() + GET_CACHE_TTL_MS,
            });
          }
          setLoadedSession({ tenantId, token: startToken });
          return;
        }

        if (epochStillValid) {
          dashboardCache.set(startKey, {
            snapshot,
            expiresAt: Date.now() + GET_CACHE_TTL_MS,
            epoch: startEpoch,
          });
        } else {
          dashboardCache.delete(startKey);
        }

        setTenant(snapshot.tenant);
        setMembers(snapshot.members);
        setRecentCashOuts(snapshot.recentCashOuts);
        setChartCashOuts(snapshot.chartCashOuts);
        setPendingTransfers(snapshot.pendingTransfers);
        setAllTransfers(snapshot.allTransfers);
        setReportSummary(snapshot.reportSummary);
        setDebtSummary(snapshot.debtSummary);
        setUpcomingRecurring(snapshot.upcomingRecurring);
        setLoadedSession({ tenantId, token: startToken });
      },
    );

    return () => {
      cancelled = true;
    };
  }, [tenantId, refreshTick, accessToken]);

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
    isLoading:
      !!tenantId &&
      !(
        loadedSession &&
        loadedSession.tenantId === tenantId &&
        loadedSession.token === accessToken
      ),
    refresh,
  };
}
