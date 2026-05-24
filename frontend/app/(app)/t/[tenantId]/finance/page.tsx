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
import Link from "next/link";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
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

  const [activeTab, setActiveTab] = useState(initialTab);

  const [selectedTransferId, setSelectedTransferId] = useState<string | null>(
    null,
  );
  const [isQrModalOpen, setIsQrModalOpen] = useState(false);
  const [isProcessing, setIsProcessing] = useState<string | null>(null);

  // Independent paginated data hooks (S: Single Responsibility, D: Dependency Inversion)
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

  // GSAP refs — header animates once when content first appears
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

  // GSAP: animate header + content once when initial data finishes loading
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
    <div className="space-y-8 pb-20">
      {/* Premium Header */}
      <div
        ref={headerRef}
        className="flex flex-col md:flex-row justify-between items-start md:items-center gap-6 bg-card p-8 rounded-[2.5rem] border border-primary/5 shadow-sm"
      >
        <div className="space-y-1">
          <h1 className="text-4xl font-heading font-black tracking-tight text-foreground">
            {t("finance.title")}
          </h1>
          <p className="text-muted-foreground font-medium">
            {t("finance.subtitle")}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Button
            onClick={() => openQuickAction()}
            className="h-14 px-6 rounded-2xl bg-primary text-primary-foreground font-bold shadow-lg shadow-primary/20 hover:scale-105 transition-transform"
          >
            <Plus className="mr-2 h-5 w-5" />
            {t("finance.newEntry")}
          </Button>
          <Button
            variant="outline"
            className="h-14 w-14 rounded-2xl border-primary/10 bg-card"
          >
            <Download className="h-5 w-5 text-muted-foreground" />
          </Button>
        </div>
      </div>

      {/* Settlement Quick Access */}
      {currentMember &&
        transfers.items?.some(
          (t) =>
            t?.from_member_id === currentMember.id && t?.status === "pending",
        ) && (
          <div className="bg-gradient-to-br from-indigo-600 via-primary to-indigo-800 p-6 md:p-8 rounded-[2rem] md:rounded-[2.5rem] shadow-xl shadow-primary/20 text-white relative overflow-hidden group">
            <div className="absolute top-0 right-0 w-64 h-64 bg-white/10 rounded-full -mr-20 -mt-20 blur-3xl group-hover:bg-white/20 transition-all duration-500" />
            <div className="relative z-10 flex flex-col md:flex-row items-center justify-between gap-6">
              <div className="space-y-2 text-center md:text-left">
                <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/20 backdrop-blur-md text-[10px] font-black uppercase tracking-widest border border-white/10">
                  <QrCode className="h-3 w-3" />
                  {t("finance.settlement.actionRequired")}
                </div>
                <h2 className="text-xl md:text-3xl font-black tracking-tight">
                  {t("finance.settlement.pendingTitle")}
                </h2>
                <p className="text-white/70 text-sm md:text-base font-medium max-w-md">
                  {t("finance.settlement.pendingDescription")}
                </p>
              </div>

              <Dialog open={isQrModalOpen} onOpenChange={setIsQrModalOpen}>
                <Button
                  className="h-12 md:h-16 px-8 md:px-10 rounded-2xl bg-white text-primary font-black text-base md:text-lg hover:bg-muted hover:scale-105 transition-all shadow-xl w-full md:w-auto"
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

                <DialogContent className="max-w-md p-0 overflow-hidden border-none shadow-2xl bg-transparent">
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
          </div>
        )}

      {/* Tabs Section */}
      <div ref={contentRef}>
        <Tabs value={activeTab} className="w-full" onValueChange={onTabChange}>
          <div className="flex flex-col md:flex-row justify-between items-start md:items-center mb-6 gap-6 overflow-hidden">
            <div className="w-full overflow-x-auto pb-4 md:pb-0 scrollbar-none -mx-4 px-4 md:mx-0 md:px-0">
              <TabsList className="bg-muted/50 p-1.5 rounded-2xl h-auto flex w-max md:w-auto flex-nowrap">
                <TabsTrigger
                  value="expenses"
                  className="rounded-xl px-6 py-2.5 data-[state=active]:bg-card data-[state=active]:shadow-sm font-bold transition-all"
                >
                  {t("finance.tabs.expenses")}
                </TabsTrigger>
                <TabsTrigger
                  value="payments"
                  className="rounded-xl px-6 py-2.5 data-[state=active]:bg-card data-[state=active]:shadow-sm font-bold transition-all"
                >
                  {t("finance.tabs.payments")}
                </TabsTrigger>
                <TabsTrigger
                  value="transfers"
                  className="rounded-xl px-6 py-2.5 data-[state=active]:bg-card data-[state=active]:shadow-sm font-bold transition-all"
                >
                  {t("finance.tabs.transfers")}
                </TabsTrigger>
                <TabsTrigger
                  value="history"
                  className="rounded-xl px-6 py-2.5 data-[state=active]:bg-card data-[state=active]:shadow-sm font-bold transition-all"
                >
                  {t("finance.tabs.auditLog")}
                </TabsTrigger>
              </TabsList>

              <div className="relative w-full md:w-64">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                <Input
                  placeholder={t("finance.searchPlaceholder")}
                  className="pl-10 h-12 rounded-xl border-primary/5 bg-card/80"
                />
              </div>
            </div>
          </div>

          <TabsContent
            value="expenses"
            className="mt-0 focus-visible:outline-none"
          >
            <div
              key={expenses.page}
              className="grid gap-4 max-h-[60vh] overflow-y-auto pr-2 custom-scrollbar relative animate-page-in"
            >
              {expenses.loading && expenses.items.length === 0 ? (
                <div className="flex items-center justify-center py-12">
                  <Loader2 className="h-6 w-6 animate-spin text-primary" />
                </div>
              ) : expenses.items.length === 0 ? (
                <Card className="border-dashed border-2 p-12 text-center rounded-[2rem]">
                  <p className="text-muted-foreground italic">
                    {t("finance.empty.expenses")}
                  </p>
                </Card>
              ) : (
                expenses.items.map((expense) => (
                  <Link
                    key={expense?.id}
                    href={`/t/${tenantId}/cash-outs/${expense?.id}`}
                  >
                    <Card className="group hover:border-primary/20 hover:shadow-md transition-all rounded-[1.5rem] border-primary/5 overflow-hidden cursor-pointer">
                      <CardContent className="p-0">
                        <div className="flex items-center justify-between p-4 md:p-6 overflow-x-auto scrollbar-none gap-6">
                          <div className="flex items-center gap-3 md:gap-4 shrink-0">
                            <div className="h-10 w-10 md:h-12 md:w-12 rounded-xl bg-destructive/5 flex items-center justify-center shrink-0">
                              <ArrowUpRight className="h-5 w-5 md:h-6 md:w-6 text-destructive" />
                            </div>
                            <div className="min-w-0">
                              <p className="font-bold text-base md:text-lg group-hover:text-primary transition-colors truncate">
                                {expense?.title}
                              </p>
                              <p className="text-[10px] text-muted-foreground font-black uppercase tracking-widest">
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
                            <p className="text-lg md:text-xl font-black text-destructive leading-none">
                              -{formatVnd(expense?.total_amount || 0)}
                            </p>
                            <span className="text-[9px] font-black uppercase bg-muted px-2 py-0.5 rounded-full text-muted-foreground mt-1 inline-block">
                              {expense?.status}
                            </span>
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                  </Link>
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
              className="grid gap-4 max-h-[60vh] overflow-y-auto pr-2 custom-scrollbar relative animate-page-in"
            >
              {payments.loading && payments.items.length === 0 ? (
                <div className="flex items-center justify-center py-12">
                  <Loader2 className="h-6 w-6 animate-spin text-primary" />
                </div>
              ) : payments.items.length === 0 ? (
                <Card className="border-dashed border-2 p-12 text-center rounded-[2rem]">
                  <p className="text-muted-foreground italic">
                    {t("finance.empty.payments")}
                  </p>
                </Card>
              ) : (
                payments.items.map((payment) => (
                  <Card
                    key={payment?.id}
                    className="group hover:border-primary/20 transition-all rounded-[1.5rem] border-primary/5 overflow-hidden"
                  >
                    <CardContent className="p-0">
                      <div className="flex items-center justify-between p-4 md:p-6">
                        <div className="flex items-center gap-3 md:gap-4 shrink-0">
                          <div className="h-10 w-10 md:h-12 md:w-12 rounded-xl bg-emerald-500/5 flex items-center justify-center shrink-0">
                            <ArrowDownLeft className="h-5 w-5 md:h-6 md:w-6 text-emerald-500" />
                          </div>
                          <div className="min-w-0">
                            <p className="font-bold text-base md:text-lg group-hover:text-primary transition-colors truncate">
                              {payment?.member_name ||
                                members.items.find(
                                  (m) => m.id === payment?.to_member_id,
                                )?.name ||
                                t("finance.member")}
                            </p>
                            <p className="text-[10px] text-muted-foreground font-black uppercase tracking-widest">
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
                        <div className="flex items-center gap-2 md:gap-4 shrink-0">
                          <div className="text-right shrink-0">
                            <p className="text-lg md:text-xl font-black text-emerald-600 leading-none">
                              +{formatVnd(payment?.amount || 0)}
                            </p>
                            <span className="text-[9px] font-black uppercase bg-muted px-2 py-0.5 rounded-full text-muted-foreground mt-1 inline-block">
                              {payment?.status}
                            </span>
                          </div>
                          {currentMember?.role && ["admin", "owner"].includes(currentMember.role) && (
                            <Button
                              variant="ghost"
                              size="icon"
                              onClick={() => handleDeleteTransfer(payment.id)}
                              disabled={isProcessing === payment.id}
                              className="text-muted-foreground hover:text-destructive hover:bg-destructive/10 rounded-full h-10 w-10 shrink-0"
                              title={t("transactions.delete")}
                            >
                              {isProcessing === payment.id ? (
                                <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />
                              ) : (
                                <Trash2 className="h-5 w-5" />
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
              className="grid gap-4 max-h-[60vh] overflow-y-auto pr-2 custom-scrollbar relative animate-page-in"
            >
              {transfers.loading && transfers.items.length === 0 ? (
                <div className="flex items-center justify-center py-12">
                  <Loader2 className="h-6 w-6 animate-spin text-primary" />
                </div>
              ) : transfers.items.length === 0 ? (
                <Card className="border-dashed border-2 p-12 text-center rounded-[2rem]">
                  <p className="text-muted-foreground italic">
                    {t("finance.empty.transfers")}
                  </p>
                </Card>
              ) : (
                transfers.items.map((transfer) => (
                  <Card
                    key={transfer?.id}
                    className="group hover:border-primary/20 transition-all rounded-[1.5rem] border-primary/5 overflow-hidden"
                  >
                    <CardContent className="p-0">
                      <div className="flex items-center justify-between p-4 md:p-6 overflow-x-auto scrollbar-none gap-6">
                        <div className="flex items-center gap-3 md:gap-4 shrink-0">
                          <div className="flex items-center gap-3 md:gap-4 min-w-0">
                            <div
                              className={`h-10 w-10 md:h-12 md:w-12 rounded-xl flex items-center justify-center shrink-0 ${getTransferStatusColor(transfer?.status).split(" ")[0]}`}
                            >
                              <ArrowRightLeft
                                className={`h-5 w-5 md:h-6 md:w-6 ${getTransferStatusColor(transfer?.status).split(" ")[1]}`}
                              />
                            </div>
                            <div className="min-w-0">
                              <p className="font-bold text-base md:text-lg group-hover:text-primary transition-colors truncate">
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
                                  className={`text-[9px] uppercase font-black px-1.5 py-0 ${getTransferStatusColor(transfer?.status)}`}
                                >
                                  {transfer?.status}
                                </Badge>
                                <p className="text-[10px] text-muted-foreground font-black uppercase tracking-widest truncate max-w-[120px]">
                                  {transfer?.description ||
                                    t("finance.transfer.defaultDescription")}
                                </p>
                              </div>
                            </div>
                          </div>
                          <div className="text-right shrink-0">
                            <p
                              className={`text-lg md:text-xl font-black leading-none ${getTransferStatusColor(transfer?.status).split(" ")[1]}`}
                            >
                              {formatVnd(transfer?.amount || 0)}
                            </p>
                            <span className="text-[9px] font-black uppercase text-muted-foreground mt-1 inline-block">
                              {transfer?.created_at
                                ? new Date(
                                    transfer.created_at,
                                  ).toLocaleDateString(intlLocale)
                                : "-"}
                            </span>
                          </div>
                        </div>

                        <div className="flex items-center justify-end gap-2 border-t pt-4 border-primary/5 md:border-t-0 md:pt-0">
                          {transfer?.status !== "completed" && (
                            <Button
                              size="sm"
                              variant="outline"
                              className="rounded-full h-8 px-3 text-[11px] font-bold"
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
                                className="rounded-full h-8 px-3 text-[11px] font-bold"
                                disabled={isProcessing === transfer?.id}
                                onClick={() => handleRequestReview(transfer.id)}
                              >
                                {t("finance.actions.review")}
                              </Button>
                            )}

                          {canApprove(transfer) && (
                            <div className="flex items-center gap-1">
                              <Button
                                size="sm"
                                className="rounded-full h-8 px-3 text-[11px] font-bold bg-emerald-600 hover:bg-emerald-700 text-white"
                                disabled={isProcessing === transfer?.id}
                                onClick={() => handleApprove(transfer.id)}
                              >
                                {t("finance.actions.approve")}
                              </Button>
                              <Button
                                size="sm"
                                variant="destructive"
                                className="rounded-full h-8 px-3 text-[11px] font-bold"
                                disabled={isProcessing === transfer?.id}
                                onClick={() => handleReject(transfer.id)}
                              >
                                {t("finance.actions.reject")}
                              </Button>
                            </div>
                          )}

                          {(currentMember?.role === "admin" ||
                            currentMember?.role === "owner") && (
                            <Button
                              size="sm"
                              variant="ghost"
                              className="rounded-full h-8 w-8 p-0 text-destructive hover:bg-destructive/10 shrink-0"
                              disabled={isProcessing === transfer?.id}
                              onClick={() => handleDeleteTransfer(transfer.id)}
                              title={t("common.delete")}
                            >
                              {isProcessing === transfer?.id ? (
                                <Loader2 className="h-4 w-4 animate-spin text-destructive" />
                              ) : (
                                <Trash2 className="h-4 w-4 text-destructive" />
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
            <Card className="rounded-[2.5rem] border-primary/5 shadow-sm overflow-hidden bg-card">
              <CardContent className="p-0">
                {activities.loading && activities.items.length === 0 ? (
                  <div className="flex items-center justify-center py-12">
                    <Loader2 className="h-6 w-6 animate-spin text-primary" />
                  </div>
                ) : (
                  <div
                    key={activities.page}
                    className="max-h-[60vh] overflow-y-auto custom-scrollbar relative animate-page-in"
                  >
                    <div className="overflow-x-auto">
                      <table className="w-full text-sm text-left">
                        <thead className="text-[10px] uppercase font-black tracking-widest text-muted-foreground bg-muted sticky top-0 z-10 shadow-sm">
                          <tr>
                            <th className="px-6 py-4">
                              {t("finance.audit.action")}
                            </th>
                            <th className="px-6 py-4">
                              {t("finance.audit.entity")}
                            </th>
                            <th className="px-6 py-4">
                              {t("finance.audit.member")}
                            </th>
                            <th className="px-6 py-4">
                              {t("finance.audit.date")}
                            </th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-border/40">
                          {(activities.items || []).map((activity) => (
                            <tr
                              key={activity?.id}
                              className="hover:bg-muted/60 transition-colors"
                            >
                              <td className="px-6 py-4">
                                <Badge
                                  variant={getActionBadgeVariant(
                                    activity?.action,
                                  )}
                                >
                                  {(
                                    activity?.action ||
                                    t("finance.audit.unknown")
                                  ).toUpperCase()}
                                </Badge>
                              </td>
                              <td className="px-6 py-4 font-bold capitalize">
                                {activity?.entity_type
                                  ? activity.entity_type.replace(/_/g, " ")
                                  : t("finance.audit.unknown")}
                              </td>
                              <td className="px-6 py-4 font-medium text-muted-foreground">
                                {activity?.member_name ||
                                  activity?.member_id ||
                                  t("finance.audit.system")}
                              </td>
                              <td className="px-6 py-4 text-muted-foreground font-medium">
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
                                className="px-6 py-12 text-center text-muted-foreground italic"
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
        </Tabs>
      </div>
      {/* Bank QR Modal */}
      <Dialog open={isQrModalOpen} onOpenChange={setIsQrModalOpen}>
        <DialogContent className="max-w-md p-0 overflow-hidden border-none shadow-2xl bg-transparent">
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
    </div>
  );
}
