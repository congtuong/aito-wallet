"use client";

import {
  use,
  useState,
  useEffect,
  useRef,
  useMemo,
  useCallback,
  Suspense,
} from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { TabTransition } from "@/components/motion/TabTransition";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
  ExpensesView,
  PaymentsView,
  TransfersView,
  HistoryView,
  getTransferStatusColor as importedGetTransferStatusColor,
  type FinanceTabState,
} from "@/components/finance/FinanceTabViews";
import { CashOutDetailPanel } from "@/components/cash-out/CashOutDetailPanel";
import { RecurringTab } from "@/components/finance/RecurringTab";
import { SettleTab } from "@/components/finance/SettleTab";
import { SettlementQuickAccess } from "@/components/finance/SettlementQuickAccess";
import { FinanceSummary } from "@/components/finance/FinanceSummary";
import { FinanceTabs } from "@/components/finance/FinanceTabs";
import { Plus, Download, Loader2 } from "lucide-react";
// Input is used by FinanceTabs; we don't reference it directly here anymore.
import {
  cashOutApi,
  paymentApi,
  transferApi,
  activityApi,
  memberApi,
} from "@/lib/api";
import type {
  CashOutResponse,
  PaymentResponse,
  TransferResponse,
  ActivityLogResponse,
  MemberResponse,
} from "@/lib/types";
import { useQuickAction } from "@/lib/quick-action-context";
import { useAuth } from "@/lib/auth";
import { toast } from "sonner";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { SimpleTransferQrModal } from "@/components/transactions/SimpleTransferQrModal";
import { usePaginatedData } from "@/lib/hooks/use-paginated-data";
import {
  useFinanceActions,
  getActionBadgeVariant,
  canApproveTransfer as canApprove,
} from "@/lib/hooks/use-finance-actions";
import { useLocale } from "@/lib/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import gsap from "gsap";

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
  const { user } = useAuth();
  const { open: openQuickAction } = useQuickAction();
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialTab = searchParams.get("tab") || "expenses";
  const cashOutIdParam = searchParams.get("cashOut");

  const [activeTab, setActiveTab] = useState(initialTab);
  const [cashOutId, setCashOutId] = useState<string | null>(cashOutIdParam);

  const [selectedTransferId, setSelectedTransferId] = useState<string | null>(
    null,
  );
  const [isQrModalOpen, setIsQrModalOpen] = useState(false);

  const members = usePaginatedData<MemberResponse>({
    fetcher: useCallback(
      (page, pageSize) => memberApi.list(tenantId, page, pageSize),
      [tenantId],
    ),
    pageSize: 100,
    deps: [tenantId],
  });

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
      async (page, pageSize) => {
        const res = await paymentApi.list(tenantId, {
          page,
          page_size: pageSize,
        });
        return {
          ...res,
          items: res.items.filter(
            (p) => p.status !== "cancelled" && p.status !== "rejected",
          ),
        };
      },
      [tenantId],
    ),
    deps: [tenantId],
  });

  const transfers = usePaginatedData<TransferResponse>({
    fetcher: useCallback(
      async (page, pageSize) => {
        const res = await transferApi.list(tenantId, page, pageSize);
        return {
          ...res,
          items: res.items.filter(
            (t) => t.status !== "cancelled" && t.status !== "rejected",
          ),
        };
      },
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

  const currentMember = useMemo(
    () => findCurrentTenantMember(members.items, user?.id),
    [members.items, user?.id],
  );

  useEffect(() => {
    const tab = searchParams.get("tab");
    if (tab && tab !== activeTab) {
      setActiveTab(tab);
    }
  }, [searchParams, activeTab]);

  const isInitialLoad = members.loading && members.items.length === 0;

  useEffect(() => {
    if (isInitialLoad || hasAnimated.current) return;
    if (!headerRef.current || !contentRef.current) return;

    hasAnimated.current = true;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        headerRef.current!,
        { y: -20, opacity: 0 },
        { y: 0, opacity: 1, duration: 0.6, ease: "power3.out" },
      );
      gsap.fromTo(
        contentRef.current!,
        { y: 20, opacity: 0 },
        { y: 0, opacity: 1, duration: 0.6, delay: 0.2, ease: "power3.out" },
      );
    });
    return () => ctx.revert();
  }, [isInitialLoad]);

  const onTabChange = (value: string) => {
    setActiveTab(value);
    const params = new URLSearchParams(searchParams);
    params.set("tab", value);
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

  const refreshTransfersAndActivity = useCallback(() => {
    transfers.refresh();
    payments.refresh();
    activities.refresh();
  }, [transfers, payments, activities]);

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
    refresh: refreshTransfersAndActivity,
    t,
  });

  // Bundle state + handlers into one object passed to each tab view.
  const tabState: FinanceTabState = {
    tenantId,
    intlLocale,
    currentMember,
    isProcessing,
    members: members.items,
    expenses: {
      items: expenses.items,
      loading: expenses.loading,
      page: expenses.page,
      pageSize: expenses.pageSize,
      totalPages: expenses.totalPages,
      setPage: expenses.setPage,
      setPageSize: expenses.setPageSize,
    },
    payments: {
      items: payments.items,
      loading: payments.loading,
      page: payments.page,
      pageSize: payments.pageSize,
      totalPages: payments.totalPages,
      setPage: payments.setPage,
      setPageSize: payments.setPageSize,
    },
    transfers: {
      items: transfers.items,
      loading: transfers.loading,
      page: transfers.page,
      pageSize: transfers.pageSize,
      totalPages: transfers.totalPages,
      setPage: transfers.setPage,
      setPageSize: transfers.setPageSize,
    },
    activities: {
      items: activities.items,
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
      <div className="flex h-[calc(100vh-8rem)] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  return (
    <div className="space-y-6 pb-20">
      {/* Header */}
      <div
        ref={headerRef}
        className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 bg-card p-5 md:p-6 rounded-xl border border-border"
      >
        <div className="space-y-0.5">
          <h1 className="text-2xl font-semibold tracking-tight">
            {t("finance.title")}
          </h1>
          <p className="text-sm text-muted-foreground">
            {t("finance.subtitle")}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button onClick={() => openQuickAction()} className="h-9 rounded-lg">
            <Plus className="mr-2 h-4 w-4" />
            {t("finance.newEntry")}
          </Button>
          <Button variant="outline" className="h-9 w-9 rounded-lg p-0">
            <Download className="h-4 w-4 text-muted-foreground" />
          </Button>
        </div>
      </div>

      {/* KPI Summary */}
      <FinanceSummary
        expenses={expenses.items}
        transfers={transfers.items}
        currentMemberId={currentMember?.id ?? null}
      />

      {/* Settlement Quick Access */}
      {currentMember && (
        <SettlementQuickAccess
          tenantId={tenantId}
          transfers={transfers.items.filter(
            (t) =>
              t.from_member_id === currentMember.id && t.status === "pending",
          )}
          members={members.items}
          onSettled={() => refreshTransfersAndActivity()}
        />
      )}

      {/* Tabs Section */}
      <div ref={contentRef}>
        <div className="w-full">
          <FinanceTabs
            activeTab={activeTab}
            primary={[
              { value: "expenses", label: t("finance.tabs.expenses") },
              { value: "payments", label: t("finance.tabs.payments") },
              { value: "transfers", label: t("finance.tabs.transfers") },
              { value: "history", label: t("finance.tabs.auditLog") },
            ]}
            tools={[
              { value: "recurring", label: t("finance.tabs.recurring") },
              { value: "settle", label: t("finance.tabs.settle") },
            ]}
            onTabChange={onTabChange}
          />

          {activeTab === "expenses" && (
            <TabTransition tabKey="expenses" direction="forward">
              <ExpensesView s={tabState} />
            </TabTransition>
          )}

          {activeTab === "payments" && (
            <TabTransition tabKey="payments" direction="forward">
              <PaymentsView s={tabState} />
            </TabTransition>
          )}

          {activeTab === "transfers" && (
            <TabTransition tabKey="transfers" direction="forward">
              <TransfersView s={tabState} />
            </TabTransition>
          )}

          {activeTab === "history" && (
            <TabTransition tabKey="history" direction="forward">
              <HistoryView s={tabState} />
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
        </div>
      </div>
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
                members.items.find(
                  (m) =>
                    m.id ===
                    transfers.items.find((t) => t.id === selectedTransferId)
                      ?.to_member_id,
                )?.name || t("finance.receiver")
              }
              onSuccess={() => refreshTransfersAndActivity()}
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
