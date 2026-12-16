"use client";

import { useCurrentTenantMemberState } from "@/lib/hooks/use-current-tenant-member";
import {
  use,
  useState,
  useEffect,
  useLayoutEffect,
  useRef,
  useCallback,
  useMemo,
  Suspense,
} from "react";
import { useSearchParams } from "next/navigation";
import { TabTransition } from "@/components/motion/TabTransition";
import { Button } from "@/components/members/ui/button";
import {
  getTransferStatusColor as importedGetTransferStatusColor,
  type FinanceTabState,
} from "@/components/finance/FinanceTabViews";
import { ActivityTab } from "@/components/finance/ActivityTab";
import { CashOutDetailPanel } from "@/components/cash-out/CashOutDetailPanel";
import { RecurringTab } from "@/components/finance/RecurringTab";
import { SettleTab } from "@/components/finance/SettleTab";
import { FinanceSnapshot } from "@/components/finance/FinanceSnapshot";
import { FinanceTabs } from "@/components/finance/FinanceTabs";
import { useSettlementTabData } from "@/components/finance/hooks/use-settlement-tab-data";
import { useRecurringTabData } from "@/components/finance/hooks/use-recurring-tab-data";
import type { ActivityFilter } from "@/components/finance/parts/ActivityFilterBar";
import { PageHero } from "@/components/layouts/PageHero";
import { HandCoins, Plus, Loader2 } from "lucide-react";
import {
  cashOutApi,
  paymentApi,
  transferApi,
  activityApi,
  memberApi,
} from "@/lib/api";
import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import type { PaymentResponse } from "@/components/transactions/types/payment";
import type { TransferResponse } from "@/components/transactions/types/transfer";
import type { ActivityLogResponse } from "@/components/members/types/activity";
import type { MemberResponse } from "@/components/members/types/member";
import { useQuickAction } from "@/components/parts/context/quick-action-context";
import { Dialog, DialogContent } from "@/components/finance/ui/dialog";
import { SimpleTransferQrModal } from "@/components/transactions/SimpleTransferQrModal";
import { usePaginatedData } from "@/components/finance/hooks/use-paginated-data";
import { useDataRefresh } from "@/lib/hooks/use-data-refresh";
import {
  useFinanceActions,
  getActionBadgeVariant,
  canApproveTransfer as canApprove,
} from "@/lib/hooks/use-finance-actions";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import { replaceQuery } from "@/lib/helpers/shallow-url";
import gsap from "gsap";
import { whenMotionAllowed } from "@/components/motion/when-motion-allowed";
import { D, E } from "@/lib/motion/tokens";

const FINANCE_TABS = ["activity", "recurring", "settle"] as const;
const ACTIVITY_FILTERS = [
  "expenses",
  "payments",
  "transfers",
  "audit",
] as const;

/** `?filter=` decides which activity slice is open (a debt request links to transfers). */
function normalizeActivityFilter(
  value: string | null,
): (typeof ACTIVITY_FILTERS)[number] | undefined {
  return ACTIVITY_FILTERS.includes(value as (typeof ACTIVITY_FILTERS)[number])
    ? (value as (typeof ACTIVITY_FILTERS)[number])
    : undefined;
}
type FinanceTabValue = (typeof FINANCE_TABS)[number];

function normalizeFinanceTab(value: string | null): FinanceTabValue {
  return FINANCE_TABS.includes(value as FinanceTabValue)
    ? (value as FinanceTabValue)
    : "activity";
}

export default function FinancePage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  return (
    <Suspense
      fallback={
        <div className="flex h-[calc(100vh-8rem)] items-center justify-center">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
        </div>
      }
    >
      <FinanceContent params={params} />
    </Suspense>
  );
}

function FinanceContent({ params }: { params: Promise<{ tenantId: string }> }) {
  const { tenantId } = use(params);
  const { open: openQuickAction } = useQuickAction();
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const searchParams = useSearchParams();
  const initialTab = normalizeFinanceTab(searchParams.get("tab"));
  const cashOutIdParam = searchParams.get("cashOut");
  const initialFilter =
    normalizeActivityFilter(searchParams.get("filter")) ?? "expenses";
  const tabParam = normalizeFinanceTab(searchParams.get("tab"));
  const filterParam =
    normalizeActivityFilter(searchParams.get("filter")) ?? "expenses";

  const [activeTab, setActiveTab] = useState(initialTab);
  const [activityFilter, setActivityFilter] =
    useState<ActivityFilter>(initialFilter);
  const [cashOutId, setCashOutId] = useState<string | null>(cashOutIdParam);
  // Panels mount on first visit and stay mounted behind <Activity>, so
  // returning to a tab keeps its state instead of remounting/refetching it.
  const [visitedTabs, setVisitedTabs] = useState<ReadonlySet<FinanceTabValue>>(
    () => new Set([initialTab]),
  );
  if (!visitedTabs.has(activeTab)) {
    const next = new Set(visitedTabs);
    next.add(activeTab);
    setVisitedTabs(next);
  }

  const [selectedTransferId, setSelectedTransferId] = useState<string | null>(
    null,
  );
  const [isQrModalOpen, setIsQrModalOpen] = useState(false);

  // Names are looked up across the whole roster, not the first page: a member
  // past the page boundary must not render as "Unknown member".
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const refreshMembers = useCallback(() => {
    memberApi
      .listAll(tenantId)
      .then(setMembers)
      .catch(() => {});
  }, [tenantId]);
  useEffect(() => {
    refreshMembers();
  }, [refreshMembers]);
  useDataRefresh(refreshMembers);

  const expenses = usePaginatedData<CashOutResponse>({
    fetcher: useCallback(
      (page, pageSize) =>
        cashOutApi.list(tenantId, { page, page_size: pageSize }),
      [tenantId],
    ),
    deps: [tenantId],
  });

  const payments = usePaginatedData<PaymentResponse>({
    fetcher: useCallback(
      // Cancelled/rejected rows are excluded by the query, so `total` and the
      // pager describe only the rows the page actually shows.
      (page, pageSize) =>
        paymentApi.list(tenantId, {
          page,
          page_size: pageSize,
          exclude_status: "cancelled,rejected",
        }),
      [tenantId],
    ),
    deps: [tenantId],
  });

  const transfers = usePaginatedData<TransferResponse>({
    fetcher: useCallback(
      (page, pageSize) =>
        transferApi.list(
          tenantId,
          page,
          pageSize,
          undefined,
          undefined,
          "cancelled,rejected",
        ),
      [tenantId],
    ),
    deps: [tenantId],
  });

  const activities = usePaginatedData<ActivityLogResponse>({
    fetcher: useCallback(
      (page, pageSize) => activityApi.list(tenantId, page, pageSize),
      [tenantId],
    ),
    deps: [tenantId],
  });

  const headerRef = useRef<HTMLDivElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);

  const { member: currentMember, loading: currentMemberLoading } =
    useCurrentTenantMemberState(tenantId);
  const settlement = useSettlementTabData(tenantId);
  // Start the Recurring queries with the page so its first tab visit paints
  // rows instead of mounting a spinner while the API request finally starts.
  const recurring = useRecurringTabData(tenantId);

  useEffect(() => {
    // Legacy links may point at the old split tabs (?tab=transfers, …).
    // Normalize them to the consolidated Activity view instead of leaving
    // the page with a tab selected that has no matching panel.
    //
    // Only URL changes should drive state here. Reading `activeTab` inside
    // this effect made a click briefly revert to the previous tab while the
    // history.replaceState update was still settling, replaying the old
    // panel's effects. The click handler already owns the local transition.
    setActiveTab(tabParam);
  }, [tabParam]);

  useEffect(() => {
    // `?filter=` drives the activity slice, so chart tiles and debt links can
    // land on the exact list they describe. Same stale-URL guard as the tab:
    // a local filter click must not be clobbered by the previous query value.
    setActivityFilter(filterParam);
  }, [filterParam]);

  // The shell stays mounted from the first render: swapping a full-page
  // skeleton for the page on a fast/cached response flashed the entire view.
  // Data regions fill in place (Snapshot placeholders, inline tab loader).
  useLayoutEffect(() => {
    if (!headerRef.current || !contentRef.current) return;
    return whenMotionAllowed(() => {
      const ctx = gsap.context(() => {
        gsap.fromTo(
          headerRef.current!,
          { y: -20, opacity: 0 },
          { y: 0, opacity: 1, duration: D.entrance, ease: E.expo },
        );
        gsap.fromTo(
          contentRef.current!,
          { y: 20, opacity: 0 },
          { y: 0, opacity: 1, duration: D.entrance, delay: 0.2, ease: E.expo },
        );
      });
      return () => ctx.revert();
    });
  }, []);

  const onTabChange = (value: string) => {
    const tab = normalizeFinanceTab(value);
    setActiveTab(tab);
    replaceQuery((params) => {
      params.set("tab", tab);
    });
  };

  // Chart tiles and debt links open the activity slice they describe.
  const onActivityFilterChange = (filter: ActivityFilter) => {
    setActiveTab("activity");
    setActivityFilter(filter);
    replaceQuery((params) => {
      params.set("tab", "activity");
      params.set("filter", filter);
    });
  };

  const openCashOut = (id: string) => {
    setCashOutId(id);
    replaceQuery((params) => {
      params.set("cashOut", id);
    });
  };

  const closeCashOut = () => {
    setCashOutId(null);
    replaceQuery((params) => {
      params.delete("cashOut");
    });
  };

  const refreshTransfers = transfers.refresh;
  const refreshPayments = payments.refresh;
  const refreshActivities = activities.refresh;
  const refreshExpenses = expenses.refresh;
  const refreshAll = useCallback(() => {
    refreshTransfers();
    refreshPayments();
    refreshActivities();
    refreshExpenses();
  }, [refreshTransfers, refreshPayments, refreshActivities, refreshExpenses]);

  const financeTabs = useMemo(
    () => [
      { value: "activity", label: t("finance.tabs.activity") },
      { value: "recurring", label: t("finance.tabs.recurring") },
      { value: "settle", label: t("finance.tabs.settle") },
    ],
    [t],
  );

  const {
    isProcessing,
    approve: handleApprove,
    reject: handleReject,
    requestReview: handleRequestReview,
    remove: handleDeleteTransfer,
  } = useFinanceActions({
    tenantId,
    transfers: transfers.items,
    payments: payments.items,
    refresh: refreshAll,
    t,
  });

  const tabState: FinanceTabState = {
    tenantId,
    intlLocale,
    currentMember,
    isProcessing,
    members,
    expenses: {
      items: expenses.items,
      total: expenses.total,
      loading: expenses.loading,
      page: expenses.page,
      pageSize: expenses.pageSize,
      totalPages: expenses.totalPages,
      setPage: expenses.setPage,
      setPageSize: expenses.setPageSize,
    },
    payments: {
      items: payments.items,
      total: payments.total,
      loading: payments.loading,
      page: payments.page,
      pageSize: payments.pageSize,
      totalPages: payments.totalPages,
      setPage: payments.setPage,
      setPageSize: payments.setPageSize,
    },
    transfers: {
      items: transfers.items,
      total: transfers.total,
      loading: transfers.loading,
      page: transfers.page,
      pageSize: transfers.pageSize,
      totalPages: transfers.totalPages,
      setPage: transfers.setPage,
      setPageSize: transfers.setPageSize,
    },
    activities: {
      items: activities.items,
      total: activities.total,
      loading: activities.loading,
      page: activities.page,
      pageSize: activities.pageSize,
      totalPages: activities.totalPages,
      setPage: activities.setPage,
      setPageSize: activities.setPageSize,
    },
    t,
    handlers: {
      onOpenCashOut: openCashOut,
      onOpenQr: (id) => {
        setSelectedTransferId(id);
        setIsQrModalOpen(true);
      },
      onApprove: handleApprove,
      onReject: handleReject,
      onRequestReview: handleRequestReview,
      onDelete: handleDeleteTransfer,
    },
    helpers: {
      getTransferStatusColor: importedGetTransferStatusColor,
      getActionBadgeVariant,
      canApprove: (transfer) => canApprove(transfer, currentMember),
    },
  };

  return (
    <div className="space-y-5 pb-20">
      <div ref={headerRef}>
        <PageHero
          eyebrow={t("finance.eyebrow")}
          title={t("finance.title")}
          subtitle={t("finance.subtitle")}
          actions={
            <>
              <Button
                type="button"
                variant="outline"
                onClick={() => onTabChange("settle")}
                className="h-9 rounded-lg bg-background/70"
              >
                <HandCoins className="mr-2 h-4 w-4" />
                {t("finance.actions.settle")}
              </Button>
              <Button
                type="button"
                onClick={() => openQuickAction()}
                className="h-9 rounded-lg"
              >
                <Plus className="mr-2 h-4 w-4" />
                {t("finance.newEntry")}
              </Button>
            </>
          }
        />
      </div>

      {/* One card for "my money" and "group money", then one chart */}
      <FinanceSnapshot
        tenantId={tenantId}
        currentMemberId={currentMember?.id ?? null}
        pairs={settlement.pairs}
        batches={settlement.batches}
        settlementsFailed={settlement.failed}
        onRefreshSettlements={settlement.refresh}
        onOpenSettle={() => onTabChange("settle")}
        onOpenExpenses={() => onActivityFilterChange("expenses")}
      />

      {/* Records surface */}
      <section
        ref={contentRef}
        className="rounded-2xl border border-border/70 bg-card/70 p-4 md:p-6"
      >
        <div className="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <h2 className="text-base font-semibold tracking-tight">
              {t("finance.snapshot.recordsTitle")}
            </h2>
            <p className="mt-0.5 text-xs text-muted-foreground">
              {t("finance.overview.subtitle")}
            </p>
          </div>
          <FinanceTabs
            activeTab={activeTab}
            tabs={financeTabs}
            onTabChange={onTabChange}
          />
        </div>

        {visitedTabs.has("activity") && (
          <TabTransition tabKey="activity" active={activeTab === "activity"}>
            <ActivityTab
              s={tabState}
              filter={activityFilter}
              onFilterChange={onActivityFilterChange}
            />
          </TabTransition>
        )}

        {visitedTabs.has("recurring") && (
          <TabTransition tabKey="recurring" active={activeTab === "recurring"}>
            <RecurringTab
              tenantId={tenantId}
              recurring={recurring.recurring}
              counts={recurring.counts}
              refreshCounts={recurring.refreshCounts}
            />
          </TabTransition>
        )}

        {visitedTabs.has("settle") && (
          <TabTransition tabKey="settle" active={activeTab === "settle"}>
            <SettleTab
              tenantId={tenantId}
              members={members}
              currentMember={currentMember}
              pairs={settlement.pairs}
              batches={settlement.batches}
              loading={currentMemberLoading || settlement.loading}
              failed={settlement.failed}
              onRefreshSettlements={settlement.refresh}
            />
          </TabTransition>
        )}
      </section>

      {/* Bank QR Modal */}
      <Dialog open={isQrModalOpen} onOpenChange={setIsQrModalOpen}>
        <DialogContent className="max-w-md p-0 overflow-hidden">
          {selectedTransferId && (
            <SimpleTransferQrModal
              tenantId={tenantId}
              transferId={selectedTransferId}
              amount={
                transfers.items.find((t) => t.id === selectedTransferId)
                  ?.amount || 0
              }
              receiverName={
                members.find(
                  (m) =>
                    m.id ===
                    transfers.items.find((t) => t.id === selectedTransferId)
                      ?.to_member_id,
                )?.name || t("finance.receiver")
              }
              onSuccess={() => refreshAll()}
            />
          )}
        </DialogContent>
      </Dialog>

      <CashOutDetailPanel
        tenantId={tenantId}
        cashOutId={cashOutId}
        onClose={closeCashOut}
        onChanged={() => {
          expenses.refresh();
          transfers.refresh();
          payments.refresh();
        }}
      />
    </div>
  );
}
