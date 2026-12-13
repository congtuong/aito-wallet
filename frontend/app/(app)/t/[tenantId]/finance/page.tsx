"use client";

import { useCurrentTenantMember } from "@/lib/hooks/use-current-tenant-member";
import { use, useState, useEffect, useRef, useCallback, Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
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
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialTab = normalizeFinanceTab(searchParams.get("tab"));
  const cashOutIdParam = searchParams.get("cashOut");
  const initialFilter =
    normalizeActivityFilter(searchParams.get("filter")) ?? "expenses";

  const [activeTab, setActiveTab] = useState(initialTab);
  const [activityFilter, setActivityFilter] =
    useState<ActivityFilter>(initialFilter);
  const [cashOutId, setCashOutId] = useState<string | null>(cashOutIdParam);

  const [selectedTransferId, setSelectedTransferId] = useState<string | null>(
    null,
  );
  const [isQrModalOpen, setIsQrModalOpen] = useState(false);

  // Names are looked up across the whole roster, not the first page: a member
  // past the page boundary must not render as "Unknown member".
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [membersLoading, setMembersLoading] = useState(true);
  const refreshMembers = useCallback(() => {
    memberApi
      .listAll(tenantId)
      .then(setMembers)
      .catch(() => {})
      .finally(() => setMembersLoading(false));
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
  const hasAnimated = useRef(false);

  const currentMember = useCurrentTenantMember(tenantId);

  useEffect(() => {
    // Legacy links may point at the old split tabs (?tab=transfers, …).
    // Normalize them to the consolidated Activity view instead of leaving
    // the page with a tab selected that has no matching panel.
    const tab = normalizeFinanceTab(searchParams.get("tab"));
    if (tab !== activeTab) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setActiveTab(tab);
    }
  }, [searchParams, activeTab]);

  useEffect(() => {
    // `?filter=` drives the activity slice, so chart tiles and debt links can
    // land on the exact list they describe.
    const filter =
      normalizeActivityFilter(searchParams.get("filter")) ?? "expenses";
    if (filter !== activityFilter) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setActivityFilter(filter);
    }
  }, [searchParams, activityFilter]);

  const isInitialLoad = membersLoading && members.length === 0;

  useEffect(() => {
    if (isInitialLoad || hasAnimated.current) return;
    if (!headerRef.current || !contentRef.current) return;

    hasAnimated.current = true;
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
  }, [isInitialLoad]);

  const onTabChange = (value: string) => {
    const tab = normalizeFinanceTab(value);
    setActiveTab(tab);
    const params = new URLSearchParams(searchParams);
    params.set("tab", tab);
    router.replace(`?${params.toString()}`, { scroll: false });
  };

  // Chart tiles and debt links open the activity slice they describe.
  const onActivityFilterChange = (filter: ActivityFilter) => {
    setActiveTab("activity");
    setActivityFilter(filter);
    const params = new URLSearchParams(searchParams);
    params.set("tab", "activity");
    params.set("filter", filter);
    router.replace(`?${params.toString()}`, { scroll: false });
  };

  const openCashOut = (id: string) => {
    setCashOutId(id);
    const params = new URLSearchParams(searchParams);
    params.set("cashOut", id);
    router.replace(`?${params.toString()}`, { scroll: false });
  };

  const closeCashOut = () => {
    setCashOutId(null);
    const params = new URLSearchParams(searchParams);
    params.delete("cashOut");
    const qs = params.toString();
    router.replace(qs ? `?${qs}` : window.location.pathname, { scroll: false });
  };

  const refreshAll = useCallback(() => {
    transfers.refresh();
    payments.refresh();
    activities.refresh();
    expenses.refresh();
  }, [transfers, payments, activities, expenses]);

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

  if (isInitialLoad) {
    return (
      <div className="space-y-6 pb-20">
        <div className="rounded-2xl border border-border/70 bg-card p-6">
          <div className="h-7 w-40 animate-pulse rounded bg-muted" />
          <div className="mt-2 h-4 w-64 animate-pulse rounded bg-muted" />
        </div>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <div
              key={i}
              className="h-28 animate-pulse rounded-xl bg-muted/60"
            />
          ))}
        </div>
        <div className="h-10 w-72 animate-pulse rounded-lg bg-muted" />
        <div className="space-y-3">
          {[0, 1, 2, 3, 4].map((i) => (
            <div
              key={i}
              className="h-24 animate-pulse rounded-xl bg-muted/60"
            />
          ))}
        </div>
      </div>
    );
  }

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
            tabs={[
              { value: "activity", label: t("finance.tabs.activity") },
              { value: "recurring", label: t("finance.tabs.recurring") },
              { value: "settle", label: t("finance.tabs.settle") },
            ]}
            onTabChange={onTabChange}
          />
        </div>

        {activeTab === "activity" && (
          <TabTransition tabKey="activity" direction="forward">
            <ActivityTab
              s={tabState}
              filter={activityFilter}
              onFilterChange={onActivityFilterChange}
            />
          </TabTransition>
        )}

        {activeTab === "recurring" && (
          <TabTransition tabKey="recurring" direction="forward">
            <RecurringTab tenantId={tenantId} />
          </TabTransition>
        )}

        {activeTab === "settle" && (
          <TabTransition tabKey="settle" direction="forward">
            <SettleTab tenantId={tenantId} />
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
