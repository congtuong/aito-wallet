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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { CashOutDetailPanel } from "@/components/cash-out/CashOutDetailPanel";
import { RecurringTab } from "@/components/finance/RecurringTab";
import { SettleTab } from "@/components/finance/SettleTab";
import {
  Plus,
  ArrowUpRight,
  ArrowDownLeft,
  Download,
  Search,
  Loader2,
  QrCode,
  ArrowRightLeft,
  Trash2,
} from "lucide-react";
import { Input } from "@/components/ui/input";
import {
  cashOutApi,
  paymentApi,
  transferApi,
  activityApi,
  memberApi,
  formatVnd,
} from "@/lib/api";
import type {
  CashOutResponse,
  PaymentResponse,
  TransferResponse,
  ActivityLogResponse,
  MemberResponse,
} from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { useQuickAction } from "@/lib/quick-action-context";
import { useAuth } from "@/lib/auth";
import { toast } from "sonner";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { SimpleTransferQrModal } from "@/components/transactions/SimpleTransferQrModal";
import { PaginationControls } from "@/components/ui/pagination-controls";
import { usePaginatedData } from "@/lib/hooks/use-paginated-data";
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
  const [isProcessing, setIsProcessing] = useState<string | null>(null);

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
        const res = await paymentApi.list(tenantId, { page, page_size: pageSize });
        return {
          ...res,
          items: res.items.filter((p) => p.status !== "cancelled" && p.status !== "rejected"),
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
          items: res.items.filter((t) => t.status !== "cancelled" && t.status !== "rejected"),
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

  const handleApprove = async (transferId: string) => {
    setIsProcessing(transferId);
    try {
      await paymentApi.approvePayment(tenantId, transferId);
      toast.success(t("finance.transfer.approved"));
      refreshTransfersAndActivity();
    } catch {
      toast.error(t("finance.transfer.approveFailed"));
    } finally {
      setIsProcessing(null);
    }
  };

  const handleReject = async (transferId: string) => {
    setIsProcessing(transferId);
    try {
      await paymentApi.rejectPayment(tenantId, transferId);
      toast.success(t("finance.transfer.rejected"));
      refreshTransfersAndActivity();
    } catch {
      toast.error(t("finance.transfer.rejectFailed"));
    } finally {
      setIsProcessing(null);
    }
  };

  const handleRequestReview = async (transferId: string) => {
    setIsProcessing(transferId);
    try {
      await paymentApi.requestReview(tenantId, transferId);
      toast.success(t("finance.transfer.reviewSent"));
      refreshTransfersAndActivity();
    } catch {
      toast.error(t("finance.transfer.reviewFailed"));
    } finally {
      setIsProcessing(null);
    }
  };

  const handleDeleteTransfer = async (transferId: string) => {
    const transfer = transfers.items.find((t) => t.id === transferId) || payments.items.find((p) => p.id === transferId);
    const hasCashOut = transfer && 'cash_out_id' in transfer && transfer.cash_out_id;
    const confirmMsg = hasCashOut
      ? t("transactions.confirmDeleteCashOutTransfer")
      : t("transactions.confirmDelete");

    if (!confirm(confirmMsg)) {
      return;
    }

    setIsProcessing(transferId);
    try {
      await transferApi.delete(tenantId, transferId);
      toast.success(t("transactions.toast.transferDeleted"));
      refreshTransfersAndActivity();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : t("transactions.toast.deleteFailed"));
      console.error(error);
    } finally {
      setIsProcessing(null);
    }
  };

  const getActionBadgeVariant = (action: string) => {
    if (!action) return "outline";
    switch (action.toLowerCase()) {
      case "create":
        return "default";
      case "update":
      case "modify":
        return "secondary";
      case "delete":
      case "remove":
        return "destructive";
      default:
        return "outline";
    }
  };

  const canApprove = (transfer: TransferResponse) => {
    if (!currentMember) return false;
    if (transfer.status !== "progressing") return false;
    return (
      transfer.to_member_id === currentMember.id ||
      currentMember.role === "owner" ||
      currentMember.role === "admin"
    );
  };

  const getTransferStatusColor = (status: string) => {
    switch (status) {
      case "pending":
        return "bg-amber-500/10 text-amber-600 border-amber-500/20";
      case "progressing":
        return "bg-blue-500/10 text-blue-600 border-blue-500/20";
      case "completed":
        return "bg-emerald-500/10 text-emerald-600 border-emerald-500/20";
      case "rejected":
        return "bg-destructive/10 text-destructive border-destructive/20";
      default:
        return "bg-slate-500/10 text-slate-500 border-slate-500/20";
    }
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
          <p className="text-sm text-muted-foreground">{t("finance.subtitle")}</p>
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

      {/* Settlement Quick Access */}
      {currentMember &&
        transfers.items?.some(
          (t) =>
            t?.from_member_id === currentMember.id && t?.status === "pending",
        ) && (
          <div className="bg-card border border-primary/40 p-5 rounded-xl flex flex-col md:flex-row items-center justify-between gap-4">
            <div className="space-y-1 text-center md:text-left">
              <div className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md bg-amber-500/10 text-amber-600 text-xs font-medium">
                <QrCode className="h-3 w-3" />
                {t("finance.settlement.actionRequired")}
              </div>
              <h2 className="text-lg font-semibold tracking-tight">
                {t("finance.settlement.pendingTitle")}
              </h2>
              <p className="text-sm text-muted-foreground max-w-md">
                {t("finance.settlement.pendingDescription")}
              </p>
            </div>

            <Dialog open={isQrModalOpen} onOpenChange={setIsQrModalOpen}>
              <Button
                className="h-9 rounded-lg"
                onClick={() => {
                  const firstDebt = transfers.items?.find(
                    (t) =>
                      t?.from_member_id === currentMember.id &&
                      t?.status === "pending",
                  );
                  if (firstDebt) setSelectedTransferId(firstDebt.id);
                  setIsQrModalOpen(true);
                }}
              >
                {t("finance.settlement.settleNow")}
              </Button>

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
                          transfers.items.find(
                            (t) => t.id === selectedTransferId,
                          )?.to_member_id,
                      )?.name || t("finance.receiver")
                    }
                    onSuccess={() => refreshTransfersAndActivity()}
                  />
                )}
              </DialogContent>
            </Dialog>
          </div>
        )}

      {/* Tabs Section */}
      <div ref={contentRef}>
        <Tabs value={activeTab} className="w-full" onValueChange={onTabChange}>
          <div className="flex flex-col md:flex-row justify-between items-start md:items-center mb-4 gap-4">
            <div className="w-full overflow-x-auto pb-2 md:pb-0">
              <TabsList className="bg-muted p-1 rounded-lg h-auto flex w-max md:w-auto">
                <TabsTrigger
                  value="expenses"
                  className="rounded-md px-4 py-1.5 data-[state=active]:bg-card text-sm"
                >
                  {t("finance.tabs.expenses")}
                </TabsTrigger>
                <TabsTrigger
                  value="payments"
                  className="rounded-md px-4 py-1.5 data-[state=active]:bg-card text-sm"
                >
                  {t("finance.tabs.payments")}
                </TabsTrigger>
                <TabsTrigger
                  value="transfers"
                  className="rounded-md px-4 py-1.5 data-[state=active]:bg-card text-sm"
                >
                  {t("finance.tabs.transfers")}
                </TabsTrigger>
                <TabsTrigger
                  value="history"
                  className="rounded-md px-4 py-1.5 data-[state=active]:bg-card text-sm"
                >
                  {t("finance.tabs.auditLog")}
                </TabsTrigger>
                <TabsTrigger
                  value="recurring"
                  className="rounded-md px-4 py-1.5 data-[state=active]:bg-card text-sm"
                >
                  {t("finance.tabs.recurring")}
                </TabsTrigger>
                <TabsTrigger
                  value="settle"
                  className="rounded-md px-4 py-1.5 data-[state=active]:bg-card text-sm"
                >
                  {t("finance.tabs.settle")}
                </TabsTrigger>
              </TabsList>
            </div>

            <div className="relative w-full md:w-64">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
              <Input
                placeholder={t("finance.searchPlaceholder")}
                className="pl-9 h-9 rounded-lg border-border bg-card"
              />
            </div>
          </div>

          <TabsContent
            value="expenses"
            className="mt-0 focus-visible:outline-none"
          >
            <div
              key={expenses.page}
              className="grid gap-3 max-h-[60vh] overflow-y-auto pr-1 custom-scrollbar animate-page-in"
            >
              {expenses.loading && expenses.items.length === 0 ? (
                <div className="flex items-center justify-center py-10">
                  <Loader2 className="h-6 w-6 animate-spin text-primary" />
                </div>
              ) : expenses.items.length === 0 ? (
                <Card className="border-dashed p-8 text-center rounded-xl">
                  <p className="text-sm text-muted-foreground">
                    {t("finance.empty.expenses")}
                  </p>
                </Card>
              ) : (
                expenses.items.map((expense) => (
                  <button
                    key={expense?.id}
                    type="button"
                    onClick={() => expense?.id && openCashOut(expense.id)}
                    className="text-left w-full"
                  >
                    <Card className="hover:border-primary/40 hover:bg-muted/30 transition-colors rounded-xl border-border overflow-hidden cursor-pointer">
                      <CardContent className="p-0">
                        <div className="flex items-center justify-between p-4 gap-4">
                          <div className="flex items-center gap-3 min-w-0">
                            <div className="h-9 w-9 rounded-lg bg-destructive/10 flex items-center justify-center shrink-0">
                              <ArrowUpRight className="h-4 w-4 text-destructive" />
                            </div>
                            <div className="min-w-0">
                              <p className="font-medium truncate">
                                {expense?.title}
                              </p>
                              <p className="text-xs text-muted-foreground">
                                {expense?.created_at
                                  ? new Date(
                                      expense.created_at,
                                    ).toLocaleDateString(intlLocale, {
                                      day: "numeric",
                                      month: "short",
                                    })
                                  : "-"}
                              </p>
                            </div>
                          </div>
                          <div className="text-right shrink-0">
                            <p className="font-semibold text-destructive">
                              -{formatVnd(expense?.total_amount || 0)}
                            </p>
                            <span className="text-xs text-muted-foreground">
                              {expense?.status}
                            </span>
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                  </button>
                ))
              )}
            </div>
            <PaginationControls
              currentPage={expenses.page}
              totalPages={expenses.totalPages}
              onPageChange={expenses.setPage}
              pageSize={expenses.pageSize}
              onPageSizeChange={expenses.setPageSize}
            />
          </TabsContent>

          <TabsContent
            value="payments"
            className="mt-0 focus-visible:outline-none"
          >
            <div
              key={payments.page}
              className="grid gap-3 max-h-[60vh] overflow-y-auto pr-1 custom-scrollbar animate-page-in"
            >
              {payments.loading && payments.items.length === 0 ? (
                <div className="flex items-center justify-center py-10">
                  <Loader2 className="h-6 w-6 animate-spin text-primary" />
                </div>
              ) : payments.items.length === 0 ? (
                <Card className="border-dashed p-8 text-center rounded-xl">
                  <p className="text-sm text-muted-foreground">
                    {t("finance.empty.payments")}
                  </p>
                </Card>
              ) : (
                payments.items.map((payment) => (
                  <Card
                    key={payment?.id}
                    className="hover:border-primary/40 transition-colors rounded-xl border-border overflow-hidden"
                  >
                    <CardContent className="p-0">
                      <div className="flex items-center justify-between p-4">
                        <div className="flex items-center gap-3 min-w-0">
                          <div className="h-9 w-9 rounded-lg bg-emerald-500/10 flex items-center justify-center shrink-0">
                            <ArrowDownLeft className="h-4 w-4 text-emerald-600" />
                          </div>
                          <div className="min-w-0">
                            <p className="font-medium truncate">
                              {payment?.member_name ||
                                members.items.find(
                                  (m) => m.id === payment?.to_member_id,
                                )?.name ||
                                t("finance.member")}
                            </p>
                            <p className="text-xs text-muted-foreground">
                              {payment?.created_at
                                ? new Date(
                                    payment.created_at,
                                  ).toLocaleDateString(intlLocale, {
                                    day: "numeric",
                                    month: "short",
                                  })
                                : "-"}
                            </p>
                          </div>
                        </div>
                        <div className="flex items-center gap-3 shrink-0">
                          <div className="text-right shrink-0">
                            <p className="font-semibold text-emerald-600">
                              +{formatVnd(payment?.amount || 0)}
                            </p>
                            <span className="text-xs text-muted-foreground">
                              {payment?.status}
                            </span>
                          </div>
                          {currentMember?.role && ["admin", "owner"].includes(currentMember.role) && (
                            <Button
                              variant="ghost"
                              size="icon"
                              onClick={() => handleDeleteTransfer(payment.id)}
                              disabled={isProcessing === payment.id}
                              className="h-8 w-8 rounded-md hover:text-destructive"
                              title={t("transactions.delete")}
                            >
                              {isProcessing === payment.id ? (
                                <Loader2 className="h-4 w-4 animate-spin" />
                              ) : (
                                <Trash2 className="h-4 w-4" />
                              )}
                            </Button>
                          )}
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                ))
              )}
            </div>
            <PaginationControls
              currentPage={payments.page}
              totalPages={payments.totalPages}
              onPageChange={payments.setPage}
              pageSize={payments.pageSize}
              onPageSizeChange={payments.setPageSize}
            />
          </TabsContent>

          <TabsContent
            value="transfers"
            className="mt-0 focus-visible:outline-none"
          >
            <div
              key={transfers.page}
              className="grid gap-3 max-h-[60vh] overflow-y-auto pr-1 custom-scrollbar animate-page-in"
            >
              {transfers.loading && transfers.items.length === 0 ? (
                <div className="flex items-center justify-center py-10">
                  <Loader2 className="h-6 w-6 animate-spin text-primary" />
                </div>
              ) : transfers.items.length === 0 ? (
                <Card className="border-dashed p-8 text-center rounded-xl">
                  <p className="text-sm text-muted-foreground">
                    {t("finance.empty.transfers")}
                  </p>
                </Card>
              ) : (
                transfers.items.map((transfer) => (
                  <Card
                    key={transfer?.id}
                    className="hover:border-primary/40 transition-colors rounded-xl border-border overflow-hidden"
                  >
                    <CardContent className="p-0">
                      <div className="flex items-center justify-between p-4 gap-4">
                        <div className="flex items-center gap-3 min-w-0">
                          <div
                            className={`h-9 w-9 rounded-lg flex items-center justify-center shrink-0 ${getTransferStatusColor(transfer?.status).split(" ")[0]}`}
                          >
                            <ArrowRightLeft
                              className={`h-4 w-4 ${getTransferStatusColor(transfer?.status).split(" ")[1]}`}
                            />
                          </div>
                          <div className="min-w-0">
                            <p className="font-medium truncate">
                              {members.items.find(
                                (m) => m.id === transfer?.from_member_id,
                              )?.name || t("finance.someone")}{" "}
                              →{" "}
                              {members.items.find(
                                (m) => m.id === transfer?.to_member_id,
                              )?.name || t("finance.someone")}
                            </p>
                            <div className="flex items-center gap-2 mt-0.5">
                              <Badge
                                variant="outline"
                                className={`text-[10px] px-1.5 py-0 h-4 rounded-sm ${getTransferStatusColor(transfer?.status)}`}
                              >
                                {transfer?.status}
                              </Badge>
                              <p className="text-xs text-muted-foreground truncate max-w-[160px]">
                                {transfer?.description ||
                                  t("finance.transfer.defaultDescription")}
                              </p>
                            </div>
                          </div>
                        </div>

                        <div className="flex items-center gap-2 shrink-0">
                          <p
                            className={`font-semibold ${getTransferStatusColor(transfer?.status).split(" ")[1]}`}
                          >
                            {formatVnd(transfer?.amount || 0)}
                          </p>
                          <span className="text-xs text-muted-foreground">
                            {transfer?.created_at
                              ? new Date(
                                  transfer.created_at,
                                ).toLocaleDateString(intlLocale)
                              : "-"}
                          </span>
                        </div>
                      </div>

                      <div className="flex items-center justify-end gap-2 border-t border-border px-4 py-2">
                        {transfer?.status !== "completed" && (
                          <Button
                            size="sm"
                            variant="outline"
                            className="rounded-md h-7 px-2 text-xs"
                            onClick={() => {
                              setSelectedTransferId(transfer.id);
                              setIsQrModalOpen(true);
                            }}
                          >
                            <QrCode className="h-3 w-3 mr-1" />
                            {t("finance.actions.qr")}
                          </Button>
                        )}

                        {transfer?.status === "pending" &&
                          transfer?.from_member_id === currentMember?.id && (
                            <Button
                              size="sm"
                              variant="outline"
                              className="rounded-md h-7 px-2 text-xs"
                              disabled={isProcessing === transfer?.id}
                              onClick={() => handleRequestReview(transfer.id)}
                            >
                              {t("finance.actions.review")}
                            </Button>
                          )}

                        {canApprove(transfer) && (
                          <>
                            <Button
                              size="sm"
                              className="rounded-md h-7 px-2 text-xs bg-emerald-600 text-white"
                              disabled={isProcessing === transfer?.id}
                              onClick={() => handleApprove(transfer.id)}
                            >
                              {t("finance.actions.approve")}
                            </Button>
                            <Button
                              size="sm"
                              variant="destructive"
                              className="rounded-md h-7 px-2 text-xs"
                              disabled={isProcessing === transfer?.id}
                              onClick={() => handleReject(transfer.id)}
                            >
                              {t("finance.actions.reject")}
                            </Button>
                          </>
                        )}

                        {(currentMember?.role === "admin" ||
                          currentMember?.role === "owner") && (
                          <Button
                            size="sm"
                            variant="ghost"
                            className="h-7 w-7 p-0 hover:text-destructive"
                            disabled={isProcessing === transfer?.id}
                            onClick={() => handleDeleteTransfer(transfer.id)}
                            title={t("common.delete")}
                          >
                            {isProcessing === transfer?.id ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin" />
                            ) : (
                              <Trash2 className="h-3.5 w-3.5" />
                            )}
                          </Button>
                        )}
                      </div>
                    </CardContent>
                  </Card>
                ))
              )}
            </div>
            <PaginationControls
              currentPage={transfers.page}
              totalPages={transfers.totalPages}
              onPageChange={transfers.setPage}
              pageSize={transfers.pageSize}
              onPageSizeChange={transfers.setPageSize}
            />
          </TabsContent>

          <TabsContent
            value="history"
            className="mt-0 focus-visible:outline-none"
          >
            <Card className="rounded-xl border border-border overflow-hidden bg-card">
              <CardContent className="p-0">
                {activities.loading && activities.items.length === 0 ? (
                  <div className="flex items-center justify-center py-10">
                    <Loader2 className="h-6 w-6 animate-spin text-primary" />
                  </div>
                ) : (
                  <div
                    key={activities.page}
                    className="max-h-[60vh] overflow-y-auto custom-scrollbar animate-page-in"
                  >
                    <div className="overflow-x-auto">
                      <table className="w-full text-sm text-left">
                        <thead className="text-xs font-medium text-muted-foreground bg-muted sticky top-0 z-10">
                          <tr>
                            <th className="px-4 py-2">
                              {t("finance.audit.action")}
                            </th>
                            <th className="px-4 py-2">
                              {t("finance.audit.entity")}
                            </th>
                            <th className="px-4 py-2">
                              {t("finance.audit.member")}
                            </th>
                            <th className="px-4 py-2">
                              {t("finance.audit.date")}
                            </th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-border/40">
                          {(activities.items || []).map((activity) => (
                            <tr
                              key={activity?.id}
                              className="hover:bg-muted/40 transition-colors"
                            >
                              <td className="px-4 py-2">
                                <Badge
                                  variant={getActionBadgeVariant(
                                    activity?.action,
                                  )}
                                  className="rounded-md"
                                >
                                  {(
                                    activity?.action ||
                                    t("finance.audit.unknown")
                                  ).toUpperCase()}
                                </Badge>
                              </td>
                              <td className="px-4 py-2 font-medium capitalize">
                                {activity?.entity_type
                                  ? activity.entity_type.replace(/_/g, " ")
                                  : t("finance.audit.unknown")}
                              </td>
                              <td className="px-4 py-2 text-muted-foreground">
                                {activity?.member_name ||
                                  activity?.member_id ||
                                  t("finance.audit.system")}
                              </td>
                              <td className="px-4 py-2 text-muted-foreground">
                                {activity?.created_at
                                  ? new Date(
                                      activity.created_at,
                                    ).toLocaleString(intlLocale)
                                  : "-"}
                              </td>
                            </tr>
                          ))}
                          {(!activities.items ||
                            activities.items.length === 0) && (
                            <tr>
                              <td
                                colSpan={4}
                                className="px-4 py-10 text-center text-sm text-muted-foreground"
                              >
                                {t("finance.empty.audit")}
                              </td>
                            </tr>
                          )}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}

                <PaginationControls
                  currentPage={activities.page}
                  totalPages={activities.totalPages}
                  onPageChange={activities.setPage}
                  pageSize={activities.pageSize}
                  onPageSizeChange={activities.setPageSize}
                />
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent
            value="recurring"
            className="mt-0 focus-visible:outline-none"
          >
            <RecurringTab tenantId={tenantId} />
          </TabsContent>

          <TabsContent
            value="settle"
            className="mt-0 focus-visible:outline-none"
          >
            <SettleTab tenantId={tenantId} />
          </TabsContent>
        </Tabs>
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
