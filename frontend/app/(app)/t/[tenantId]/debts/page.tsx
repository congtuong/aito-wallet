"use client";

import { use, useEffect, useState, useRef, useMemo, useCallback } from "react";
import gsap from "gsap";
import {
  Receipt,
  Search,
  Loader2,
  ArrowRight,
  TrendingDown,
  User,
  QrCode,
  CheckCircle2,
  Wallet,
  Trash2,
} from "lucide-react";
import {
  memberApi,
  transferApi,
  paymentApi,
  settlementApi,
  formatVnd,
} from "@/lib/api";
import { toast } from "sonner";
import type {
  DebtPair,
  DebtSummaryResponse,
  MemberResponse,
  NetDebtPair,
  SettlementBatchResponse,
  TransferResponse,
} from "@/lib/types";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/auth";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { SimpleTransferQrModal } from "@/components/transactions/SimpleTransferQrModal";
import { SettlementQrModal } from "@/components/transactions/SettlementQrModal";
import { PaginationControls } from "@/components/ui/pagination-controls";
import { usePaginatedData } from "@/lib/hooks/use-paginated-data";
import { useLocale } from "@/lib/locale-context";

function getStatusBadge(status: string) {
  switch (status) {
    case "completed":
      return "bg-emerald-500/10 text-emerald-600 border-emerald-500/20";
    case "progressing":
      return "bg-blue-500/10 text-blue-600 border-blue-500/20";
    case "partially_paid":
      return "bg-purple-500/10 text-purple-600 border-purple-500/20";
    case "pending":
      return "bg-amber-500/10 text-amber-600 border-amber-500/20";
    default:
      return "bg-slate-500/10 text-slate-600 border-slate-500/20";
  }
}

export default function DebtsPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const { tenantId } = use(params);
  const { user } = useAuth();
  const { t } = useLocale();
  const containerRef = useRef<HTMLDivElement>(null);

  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [activeStatus, setActiveStatus] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [summary, setSummary] = useState<DebtSummaryResponse | null>(null);
  const [summaryKey, setSummaryKey] = useState(0);

  const [selectedTransferId, setSelectedTransferId] = useState<string | null>(
    null,
  );
  const [isQrModalOpen, setIsQrModalOpen] = useState(false);
  const [isApproving, setIsApproving] = useState<string | null>(null);
  const [isDeleting, setIsDeleting] = useState<string | null>(null);

  const [debtPairs, setDebtPairs] = useState<DebtPair[]>([]);
  const [settlementTarget, setSettlementTarget] = useState<DebtPair | null>(
    null,
  );
  const [isSettlementModalOpen, setIsSettlementModalOpen] = useState(false);

  const [simplifiedDebts, setSimplifiedDebts] = useState<NetDebtPair[]>([]);
  const [isBulkCreating, setIsBulkCreating] = useState(false);

  const [settlementBatches, setSettlementBatches] = useState<
    SettlementBatchResponse[]
  >([]);
  const [viewBatch, setViewBatch] = useState<SettlementBatchResponse | null>(
    null,
  );
  const [isViewBatchModalOpen, setIsViewBatchModalOpen] = useState(false);

  const statusTabs = useMemo(
    () => [
      { value: "", label: t("debts.tabs.all") },
      { value: "pending", label: t("debts.tabs.pending") },
      { value: "progressing", label: t("debts.tabs.progressing") },
      { value: "completed", label: t("debts.tabs.completed") },
      { value: "settlements", label: t("settlement.tab.title") },
    ],
    [t],
  );

  // Debounce search — update debounced value after 300ms of inactivity
  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(searchQuery), 300);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  const transfers = usePaginatedData<TransferResponse>({
    fetcher: useCallback(
      async (page, pageSize) => {
        const res = await transferApi.list(
          tenantId,
          page,
          pageSize,
          activeStatus || undefined,
          debouncedSearch || undefined,
        );
        return {
          ...res,
          items: res.items.filter(
            (t) => t.status !== "cancelled" && t.status !== "rejected",
          ),
        };
      },
      [tenantId, activeStatus, debouncedSearch],
    ),
    deps: [tenantId, activeStatus, debouncedSearch],
  });

  // Fetch debt summary (aggregated across all transfers)
  const refreshSummary = useCallback(() => setSummaryKey((k) => k + 1), []);

  useEffect(() => {
    let cancelled = false;
    transferApi
      .debtSummary(tenantId)
      .then((data) => {
        if (!cancelled) setSummary(data);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [tenantId, summaryKey]);

  useEffect(() => {
    memberApi
      .list(tenantId, 1, 100)
      .then((res) => setMembers(res.items))
      .catch((err) => console.error(err));
  }, [tenantId]);

  const currentMember = useMemo(
    () => findCurrentTenantMember(members, user?.id),
    [members, user?.id],
  );

  const refreshDebtPairs = useCallback(() => {
    settlementApi
      .debtPairs(tenantId)
      .then((data) => setDebtPairs(data))
      .catch(() => {});
  }, [tenantId]);

  useEffect(() => {
    if (currentMember) refreshDebtPairs();
  }, [currentMember, refreshDebtPairs]);

  const refreshSettlementBatches = useCallback(() => {
    settlementApi
      .list(tenantId, undefined, "participant")
      .then((data) => setSettlementBatches(data))
      .catch(() => {});
  }, [tenantId]);

  useEffect(() => {
    if (activeStatus === "settlements" && currentMember) {
      refreshSettlementBatches();
    }
  }, [activeStatus, currentMember, refreshSettlementBatches]);

  const refreshSimplifiedDebts = useCallback(() => {
    settlementApi
      .simplified(tenantId)
      .then((data) => setSimplifiedDebts(data))
      .catch(() => {});
  }, [tenantId]);

  useEffect(() => {
    if (currentMember) refreshSimplifiedDebts();
  }, [currentMember, refreshSimplifiedDebts]);

  const handleBulkCreate = async (scope: "self" | "tenant") => {
    setIsBulkCreating(true);
    try {
      const batches = await settlementApi.bulkCreate(tenantId, { scope });
      toast.success(
        scope === "self"
          ? "Net settlements created for your debts"
          : "All net settlements created",
      );
      if (batches.length > 0) {
        refreshSettlementBatches();
        refreshSimplifiedDebts();
        refreshDebtPairs();
        setActiveStatus("settlements");
      }
    } catch (error) {
      console.error(error);
      toast.error("Failed to create net settlements");
    } finally {
      setIsBulkCreating(false);
    }
  };

  const hasAnimated = useRef(false);
  useEffect(() => {
    if (transfers.loading || hasAnimated.current) return;
    if (!containerRef.current) return;
    hasAnimated.current = true;
    const ctx = gsap.context(() => {
      gsap.from(".animate-header", {
        y: -20,
        opacity: 0,
        duration: 0.6,
        ease: "power3.out",
      });
      gsap.from(".animate-summary", {
        y: 20,
        opacity: 0,
        duration: 0.6,
        delay: 0.2,
        ease: "power3.out",
      });
      gsap.from(".animate-list", {
        y: 20,
        opacity: 0,
        duration: 0.6,
        delay: 0.4,
        ease: "power3.out",
      });
    }, containerRef);
    return () => ctx.revert();
  }, [transfers.loading]);

  const handleApprove = async (transferId: string) => {
    setIsApproving(transferId);
    try {
      await paymentApi.approvePayment(tenantId, transferId);
      toast.success(t("debts.toast.approved"));
      transfers.refresh();
      refreshSummary();
    } catch (error) {
      console.error(error);
      toast.error(t("debts.toast.approveFailed"));
    } finally {
      setIsApproving(null);
    }
  };

  const handleDeleteTransfer = async (transferId: string) => {
    const transfer = transfers.items.find((t) => t.id === transferId);
    const hasCashOut = transfer && transfer.cash_out_id;
    const confirmMsg = hasCashOut
      ? t("transactions.confirmDeleteCashOutTransfer")
      : t("transactions.confirmDelete");

    if (!confirm(confirmMsg)) {
      return;
    }

    setIsDeleting(transferId);
    try {
      await transferApi.delete(tenantId, transferId);
      toast.success(t("transactions.toast.transferDeleted"));
      transfers.refresh();
      refreshSummary();
    } catch (error) {
      toast.error(
        error instanceof Error
          ? error.message
          : t("transactions.toast.deleteFailed"),
      );
      console.error(error);
    } finally {
      setIsDeleting(null);
    }
  };

  const getMemberName = (id: string) =>
    members.find((m) => m.id === id)?.name || t("debts.unknown");

  if (transfers.loading && transfers.items.length === 0) {
    return (
      <div className="flex h-[calc(100vh-8rem)] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  return (
    <div ref={containerRef} className="space-y-8 pb-20">
      {/* Header */}
      <div className="animate-header flex flex-col md:flex-row justify-between items-start md:items-center gap-6 bg-card p-8 rounded-[2.5rem] border border-primary/5 shadow-sm">
        <div className="space-y-1">
          <h1 className="text-4xl font-heading font-black tracking-tight text-foreground flex items-center gap-3">
            <Receipt className="h-8 w-8 text-primary" />
            {t("debts.title")}
          </h1>
          <p className="text-muted-foreground font-medium">
            {t("debts.subtitle")}
          </p>
        </div>

        <div className="relative w-full md:w-96">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder={t("debts.searchPlaceholder")}
            className="pl-12 h-12 rounded-xl border-primary/5 bg-card shadow-sm"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>
      </div>

      {/* Summary Cards */}
      <div className="animate-summary grid grid-cols-1 md:grid-cols-3 gap-6">
        <Card className="rounded-[2rem] border-primary/5 shadow-sm bg-card overflow-hidden relative group">
          <div className="absolute top-0 right-0 p-4 opacity-10 group-hover:opacity-20 transition-opacity">
            <TrendingDown className="h-12 w-12 text-destructive" />
          </div>
          <CardHeader className="pb-2">
            <CardDescription className="text-[10px] uppercase font-black tracking-widest">
              {t("debts.summary.remainingDebt")}
            </CardDescription>
            <CardTitle className="text-3xl font-black text-destructive">
              {formatVnd(summary?.my_remaining_amount || 0)}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground font-medium">
              {(summary?.my_remaining_amount || 0) > 0
                ? t("debts.summary.haveDebt")
                : t("debts.summary.clear")}
            </p>
          </CardContent>
        </Card>

        <Card className="rounded-[2rem] border-primary/5 shadow-sm bg-card overflow-hidden relative group">
          <div className="absolute top-0 right-0 p-4 opacity-10 group-hover:opacity-20 transition-opacity">
            <Wallet className="h-12 w-12 text-emerald-600" />
          </div>
          <CardHeader className="pb-2">
            <CardDescription className="text-[10px] uppercase font-black tracking-widest">
              {t("debts.summary.credit")}
            </CardDescription>
            <CardTitle className="text-3xl font-black text-emerald-600">
              {formatVnd(summary?.my_credit || 0)}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground font-medium">
              {(summary?.my_credit || 0) > 0
                ? t("debts.summary.creditAvailable")
                : t("debts.summary.noCredit")}
            </p>
          </CardContent>
        </Card>

        <Card className="rounded-[2rem] border-primary/5 shadow-sm bg-indigo-600 text-white overflow-hidden relative group">
          <div className="absolute inset-0 bg-[url('https://www.transparenttextures.com/patterns/carbon-fibre.png')] opacity-10" />
          <CardHeader className="pb-2 relative z-10">
            <CardDescription className="text-[10px] uppercase font-black tracking-widest text-white/70">
              {t("debts.summary.awaitingVerification")}
            </CardDescription>
            <CardTitle className="text-3xl font-black">
              {`${(summary?.progressing_count || 0) + (summary?.partially_paid_count || 0)} reviewing`}
            </CardTitle>
          </CardHeader>
          <CardContent className="relative z-10">
            <p className="text-xs text-white/70 font-medium">
              {t("debts.summary.reviewing")}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Settle All Section */}
      {debtPairs.length > 0 && (
        <div className="animate-list rounded-[2.5rem] border border-primary/5 bg-card shadow-sm overflow-hidden">
          <div className="p-6 pb-2">
            <div className="flex items-center gap-3">
              <Wallet className="h-5 w-5 text-primary" />
              <h2 className="text-lg font-black tracking-tight">
                {t("debts.settleAll.title")}
              </h2>
            </div>
            <p className="text-sm text-muted-foreground mt-1">
              {t("debts.settleAll.subtitle")}
            </p>
          </div>
          <div className="p-6 pt-2 space-y-3">
            {debtPairs.map((pair) => (
              <Card
                key={pair.to_member_id}
                className="group hover:border-primary/20 hover:shadow-md transition-all rounded-[1.5rem] border-primary/5 bg-card"
              >
                <CardContent className="p-4 md:p-6">
                  <div className="flex items-center justify-between gap-4">
                    <div className="flex items-center gap-4 min-w-0">
                      <div className="h-10 w-10 md:h-12 md:w-12 rounded-xl bg-primary/5 flex items-center justify-center shrink-0">
                        <User className="h-5 w-5 md:h-6 md:w-6 text-primary" />
                      </div>
                      <div className="min-w-0">
                        <p className="font-black text-base md:text-lg truncate">
                          {pair.to_member_name}
                        </p>
                        <p className="text-xs text-muted-foreground font-medium">
                          {t("debts.settleAll.transfers", {
                            count: pair.transfer_count,
                          })}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-4 shrink-0">
                      <p className="text-xl md:text-2xl font-black text-primary">
                        {formatVnd(pair.remaining_amount)}
                      </p>
                      <Button
                        className="h-10 px-4 md:h-12 md:px-6 rounded-xl bg-primary text-primary-foreground font-bold shadow-lg shadow-primary/10 hover:scale-105 transition-transform"
                        onClick={() => {
                          setSettlementTarget(pair);
                          setIsSettlementModalOpen(true);
                        }}
                      >
                        <QrCode className="md:mr-2 h-4 w-4 md:h-5 md:w-5" />
                        <span className="hidden md:inline">
                          {t("debts.settleAll.settleBtn")}
                        </span>
                      </Button>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      )}

      {/* Simplified Debts Section */}
      {simplifiedDebts.length > 0 && (
        <div className="animate-list rounded-[2.5rem] border border-primary/5 bg-card shadow-sm overflow-hidden">
          <div className="p-6 pb-2">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <Wallet className="h-5 w-5 text-primary" />
                <h2 className="text-lg font-black tracking-tight">
                  {t("debts.simplified.title")}
                </h2>
              </div>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  className="rounded-xl font-bold border-primary/10 hover:bg-primary/5 hover:text-primary"
                  onClick={() => handleBulkCreate("self")}
                  disabled={isBulkCreating}
                >
                  {isBulkCreating ? (
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  ) : null}
                  {t("debts.simplified.bulkCreateSelf")}
                </Button>
                {(currentMember?.role === "admin" ||
                  currentMember?.role === "owner") && (
                  <Button
                    variant="outline"
                    size="sm"
                    className="rounded-xl font-bold border-primary/10 hover:bg-primary/5 hover:text-primary"
                    onClick={() => handleBulkCreate("tenant")}
                    disabled={isBulkCreating}
                  >
                    {t("debts.simplified.bulkCreateTenant")}
                  </Button>
                )}
              </div>
            </div>
            <p className="text-sm text-muted-foreground mt-1">
              {t("debts.simplified.subtitle")}
            </p>
          </div>
          <div className="p-6 pt-2 space-y-3">
            {simplifiedDebts.map((pair) => (
              <Card
                key={`${pair.from_member_id}-${pair.to_member_id}`}
                className="group hover:border-primary/20 hover:shadow-md transition-all rounded-[1.5rem] border-primary/5 bg-card"
              >
                <CardContent className="p-4 md:p-6">
                  <div className="flex items-center justify-between gap-4">
                    <div className="flex items-center gap-4 min-w-0">
                      <div className="flex items-center gap-2 min-w-0">
                        <div className="min-w-0">
                          <p className="text-[10px] uppercase font-black tracking-widest text-muted-foreground leading-none mb-1">
                            {t("settlement.tab.from")}
                          </p>
                          <p className="font-black text-base md:text-lg truncate">
                            {pair.from_member_name}
                          </p>
                        </div>
                        <ArrowRight className="h-4 w-4 text-muted-foreground/30 shrink-0" />
                        <div className="min-w-0">
                          <p className="text-[10px] uppercase font-black tracking-widest text-muted-foreground leading-none mb-1">
                            {t("settlement.tab.to")}
                          </p>
                          <p className="font-black text-base md:text-lg truncate">
                            {pair.to_member_name}
                          </p>
                        </div>
                      </div>
                    </div>
                    <div className="flex items-center gap-4 shrink-0">
                      <p className="text-xl md:text-2xl font-black text-primary">
                        {formatVnd(pair.net_amount)}
                      </p>
                      {(pair.from_member_id === currentMember?.id ||
                        currentMember?.role === "admin" ||
                        currentMember?.role === "owner") && (
                        <Button
                          className="h-10 px-4 md:h-12 md:px-6 rounded-xl bg-primary text-primary-foreground font-bold shadow-lg shadow-primary/10 hover:scale-105 transition-transform"
                          onClick={() => {
                            setSettlementTarget({
                              from_member_id: pair.from_member_id,
                              to_member_id: pair.to_member_id,
                              to_member_name: pair.to_member_name,
                              total_amount: pair.net_amount,
                              paid_amount: 0,
                              remaining_amount: pair.net_amount,
                              transfer_count: 1,
                            });
                            setIsSettlementModalOpen(true);
                          }}
                        >
                          <QrCode className="md:mr-2 h-4 w-4 md:h-5 md:w-5" />
                          <span className="hidden md:inline">
                            {t("debts.simplified.settleBtn")}
                          </span>
                        </Button>
                      )}
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      )}

      {/* Transfer List / Settlement Batches */}
      <div className="animate-list rounded-[2.5rem] border border-primary/5 bg-card shadow-sm overflow-hidden">
        <div className="flex items-center gap-2 p-6 pb-0">
          {statusTabs.map((tab) => (
            <Button
              key={tab.value}
              variant={activeStatus === tab.value ? "default" : "outline"}
              size="sm"
              className={`
                  rounded-xl font-bold transition-all
                  ${
                    activeStatus === tab.value
                      ? "bg-primary text-primary-foreground shadow-lg shadow-primary/20"
                      : "border-primary/10 hover:bg-primary/5 hover:text-primary"
                  }
                `}
              onClick={() => setActiveStatus(tab.value)}
            >
              {tab.label}
            </Button>
          ))}
        </div>

        {activeStatus === "settlements" ? (
          /* Settlement Batches List */
          <div className="p-6 space-y-4">
            {settlementBatches.length === 0 ? (
              <div className="flex flex-col items-center gap-4 py-12">
                <Wallet className="h-12 w-12 text-primary/20" />
                <p className="text-muted-foreground font-medium italic">
                  {t("settlement.tab.empty")}
                </p>
              </div>
            ) : (
              settlementBatches.map((batch) => (
                <Card
                  key={batch.id}
                  className="group hover:border-primary/20 hover:shadow-md transition-all rounded-[1.5rem] border-primary/5 bg-card"
                >
                  <CardContent className="p-4 md:p-6">
                    <div className="flex items-center justify-between gap-4">
                      <div className="flex items-center gap-4 min-w-0">
                        <div className="flex items-center gap-2 min-w-0">
                          <div className="min-w-0">
                            <p className="text-[10px] uppercase font-black tracking-widest text-muted-foreground leading-none mb-1">
                              {t("settlement.tab.from")}
                            </p>
                            <p className="font-black text-base md:text-lg truncate">
                              {batch.from_member_name ||
                                getMemberName(batch.from_member_id)}
                            </p>
                          </div>
                          <ArrowRight className="h-4 w-4 text-muted-foreground/30 shrink-0" />
                          <div className="min-w-0">
                            <p className="text-[10px] uppercase font-black tracking-widest text-muted-foreground leading-none mb-1">
                              {t("settlement.tab.to")}
                            </p>
                            <p className="font-black text-base md:text-lg truncate">
                              {batch.to_member_name ||
                                getMemberName(batch.to_member_id)}
                            </p>
                          </div>
                        </div>
                      </div>
                      <div className="flex items-center gap-4 shrink-0">
                        <div className="text-right">
                          <div className="flex items-center gap-2 justify-end">
                            <Badge
                              variant="outline"
                              className={`text-[9px] uppercase font-black px-2 py-0 h-5 ${getStatusBadge(batch.status === "paid" ? "completed" : batch.status === "cancelled" ? "" : "pending")}`}
                            >
                              {batch.status === "paid"
                                ? t("settlement.tab.statusPaid")
                                : batch.status === "cancelled"
                                  ? t("settlement.tab.statusCancelled")
                                  : t("settlement.tab.statusPending")}
                            </Badge>
                          </div>
                          {batch.status === "pending" ? (
                            <div className="mt-1">
                              <p className="text-lg md:text-xl font-black text-primary">
                                {formatVnd(batch.remaining_amount)}
                              </p>
                              {batch.paid_amount > 0 && (
                                <p className="text-[10px] text-muted-foreground font-medium">
                                  {t("settlement.qr.alreadyPaid", {
                                    amount: formatVnd(batch.paid_amount),
                                  })}
                                </p>
                              )}
                            </div>
                          ) : (
                            <p className="text-lg md:text-xl font-black text-primary mt-1">
                              {formatVnd(batch.paid_amount)}
                            </p>
                          )}
                        </div>
                        <div className="flex items-center gap-2">
                          <Button
                            className="h-10 px-4 md:h-12 md:px-6 rounded-xl bg-primary text-primary-foreground font-bold shadow-lg shadow-primary/10 hover:scale-105 transition-transform"
                            onClick={() => {
                              setViewBatch(batch);
                              setIsViewBatchModalOpen(true);
                            }}
                          >
                            {t("settlement.tab.viewBatch")}
                          </Button>
                        </div>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              ))
            )}
          </div>
        ) : (
          <>
            <div
              key={transfers.page}
              className="animate-page-in max-h-[60vh] overflow-y-auto custom-scrollbar p-6"
            >
              {transfers.items.length === 0 ? (
                <div className="flex flex-col items-center gap-4 py-12">
                  <CheckCircle2 className="h-12 w-12 text-emerald-500/20" />
                  <p className="text-muted-foreground font-medium italic">
                    {activeStatus
                      ? t("debts.empty.byStatus", { status: activeStatus })
                      : t("debts.empty.none")}
                  </p>
                </div>
              ) : (
                <div className="space-y-4">
                  {transfers.items.map((debt) => (
                    <Card
                      key={debt.id}
                      className="group hover:border-primary/20 hover:shadow-md transition-all rounded-[1.5rem] border-primary/5 overflow-hidden bg-card"
                    >
                      <CardContent className="p-0">
                        <div className="flex items-center justify-between p-4 md:p-6 gap-8 overflow-x-auto scrollbar-none">
                          <div className="flex items-center justify-start gap-4 md:gap-6 shrink-0">
                            <div className="flex items-center gap-3 min-w-0">
                              <div className="h-10 w-10 md:h-12 md:w-12 rounded-xl bg-muted flex items-center justify-center shrink-0">
                                <User className="h-5 w-5 md:h-6 md:w-6 text-slate-400" />
                              </div>
                              <div className="min-w-0">
                                <p className="text-[10px] uppercase font-black tracking-widest text-muted-foreground leading-none mb-1">
                                  {t("debts.labels.debtor")}
                                </p>
                                <p className="font-black text-base md:text-lg truncate">
                                  {debt.from_member_id
                                    ? getMemberName(debt.from_member_id)
                                    : t("debts.system")}
                                </p>
                              </div>
                            </div>

                            <ArrowRight className="h-4 w-4 md:h-5 md:w-5 text-muted-foreground/30" />

                            <div className="flex items-center gap-3 min-w-0">
                              <div className="h-10 w-10 md:h-12 md:w-12 rounded-xl bg-primary/5 flex items-center justify-center shrink-0">
                                <User className="h-5 w-5 md:h-6 md:w-6 text-primary" />
                              </div>
                              <div className="min-w-0">
                                <p className="text-[10px] uppercase font-black tracking-widest text-muted-foreground leading-none mb-1">
                                  {t("debts.labels.creditor")}
                                </p>
                                <p className="font-black text-base md:text-lg truncate">
                                  {getMemberName(debt.to_member_id)}
                                </p>
                              </div>
                            </div>
                          </div>

                          <div className="flex items-center justify-end gap-4 md:gap-8 shrink-0">
                            <div className="text-left md:text-right">
                              <p className="text-xl md:text-2xl font-black text-primary">
                                {formatVnd(debt.remaining_amount)}
                              </p>
                              <div className="flex items-center md:justify-end gap-2 mt-1">
                                <Badge
                                  variant="outline"
                                  className={`text-[9px] uppercase font-black px-2 py-0 h-5 shrink-0 ${getStatusBadge(debt.status)}`}
                                >
                                  {debt.status}
                                </Badge>
                                {debt.paid_amount > 0 && (
                                  <span className="text-[10px] text-muted-foreground font-medium uppercase tracking-tight truncate max-w-[100px] md:max-w-[120px]">
                                    {t("settlement.qr.alreadyPaid", {
                                      amount: formatVnd(debt.paid_amount),
                                    })}
                                  </span>
                                )}
                                {!debt.paid_amount && (
                                  <span className="text-[10px] text-muted-foreground font-medium uppercase tracking-tight truncate max-w-[100px] md:max-w-[120px]">
                                    {debt.description ||
                                      t("debts.description.default")}
                                  </span>
                                )}
                              </div>
                            </div>

                            <div className="flex items-center gap-2 md:gap-3">
                              {/* Approve Action */}
                              {debt.status === "progressing" &&
                                (currentMember?.id === debt.to_member_id ||
                                  currentMember?.role === "admin" ||
                                  currentMember?.role === "owner") && (
                                  <Button
                                    className="h-10 md:h-12 px-4 md:px-6 rounded-xl bg-emerald-600 text-white font-bold shadow-lg shadow-emerald-600/20 hover:scale-105 transition-all shrink-0"
                                    onClick={() => handleApprove(debt.id)}
                                    disabled={isApproving === debt.id}
                                  >
                                    {isApproving === debt.id ? (
                                      <Loader2 className="md:mr-2 h-4 w-4 md:h-5 md:w-5 animate-spin" />
                                    ) : (
                                      <CheckCircle2 className="md:mr-2 h-4 w-4 md:h-5 md:w-5" />
                                    )}
                                    <span className="hidden md:inline">
                                      {t("debts.actions.approve")}
                                    </span>
                                  </Button>
                                )}

                              {debt.status !== "completed" && (
                                <Button
                                  className="h-10 px-4 md:h-12 md:px-6 rounded-xl bg-primary text-primary-foreground font-bold shadow-lg shadow-primary/10 hover:scale-105 transition-transform shrink-0"
                                  onClick={() => {
                                    setSelectedTransferId(debt.id);
                                    setIsQrModalOpen(true);
                                  }}
                                  disabled={
                                    debt.status === "progressing" &&
                                    currentMember?.id === debt.from_member_id
                                  }
                                >
                                  {debt.status === "progressing" &&
                                  currentMember?.id === debt.from_member_id ? (
                                    <Loader2 className="md:mr-2 h-4 w-4 md:h-5 md:w-5 animate-spin" />
                                  ) : (
                                    <QrCode className="md:mr-2 h-4 w-4 md:h-5 md:w-5" />
                                  )}
                                  <span className="hidden md:inline">
                                    {debt.status === "progressing" &&
                                    currentMember?.id === debt.from_member_id
                                      ? t("debts.actions.awaitingReview")
                                      : t("debts.actions.settle")}
                                  </span>
                                  <span className="md:hidden">
                                    {debt.status === "progressing" &&
                                    currentMember?.id === debt.from_member_id
                                      ? ""
                                      : ""}
                                  </span>
                                </Button>
                              )}

                              {(currentMember?.role === "admin" ||
                                currentMember?.role === "owner") && (
                                <Button
                                  variant="ghost"
                                  size="icon"
                                  className="h-10 w-10 md:h-12 md:w-12 rounded-xl text-destructive hover:bg-destructive/10 shrink-0"
                                  disabled={isDeleting === debt.id}
                                  onClick={() => handleDeleteTransfer(debt.id)}
                                  title={t("common.delete")}
                                >
                                  {isDeleting === debt.id ? (
                                    <Loader2 className="h-5 w-5 animate-spin text-destructive" />
                                  ) : (
                                    <Trash2 className="h-5 w-5 text-destructive" />
                                  )}
                                </Button>
                              )}
                            </div>
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              )}
            </div>

            {activeStatus !== "settlements" && (
              <PaginationControls
                currentPage={transfers.page}
                totalPages={transfers.totalPages}
                onPageChange={transfers.setPage}
                pageSize={transfers.pageSize}
                onPageSizeChange={transfers.setPageSize}
              />
            )}
          </>
        )}
      </div>

      {/* QR Modal */}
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
              receiverName={getMemberName(
                transfers.items.find((t) => t.id === selectedTransferId)
                  ?.to_member_id || "",
              )}
              onSuccess={() => {
                transfers.refresh();
                refreshSummary();
              }}
            />
          )}
        </DialogContent>
      </Dialog>

      {/* Settlement QR Modal */}
      <Dialog
        open={isSettlementModalOpen}
        onOpenChange={setIsSettlementModalOpen}
      >
        <DialogContent className="max-w-md p-0 overflow-hidden border-none shadow-2xl bg-transparent">
          {settlementTarget && (
            <SettlementQrModal
              tenantId={tenantId}
              toMemberId={settlementTarget.to_member_id}
              toMemberName={settlementTarget.to_member_name}
              totalAmount={settlementTarget.total_amount}
              transferCount={settlementTarget.transfer_count}
              isCreditor={
                currentMember?.id === settlementTarget.to_member_id ||
                currentMember?.role === "admin" ||
                currentMember?.role === "owner"
              }
              isDebtor={
                !!settlementTarget.from_member_id &&
                (currentMember?.id === settlementTarget.from_member_id ||
                  currentMember?.role === "admin" ||
                  currentMember?.role === "owner")
              }
              fromMemberId={settlementTarget.from_member_id ?? undefined}
              onClose={() => {
                setIsSettlementModalOpen(false);
                setSettlementTarget(null);
              }}
              onSuccess={() => {
                transfers.refresh();
                refreshSummary();
                refreshDebtPairs();
                refreshSettlementBatches();
              }}
            />
          )}
        </DialogContent>
      </Dialog>

      {/* View Batch Modal */}
      <Dialog
        open={isViewBatchModalOpen}
        onOpenChange={setIsViewBatchModalOpen}
      >
        <DialogContent className="max-w-md p-0 overflow-hidden border-none shadow-2xl bg-transparent">
          {viewBatch && (
            <SettlementQrModal
              tenantId={tenantId}
              toMemberId={viewBatch.to_member_id}
              toMemberName={
                viewBatch.to_member_name ||
                getMemberName(viewBatch.to_member_id)
              }
              totalAmount={viewBatch.remaining_amount}
              transferCount={viewBatch.transfer_count}
              isCreditor={
                currentMember?.id === viewBatch.to_member_id ||
                currentMember?.role === "admin" ||
                currentMember?.role === "owner"
              }
              isDebtor={
                currentMember?.id === viewBatch.from_member_id ||
                currentMember?.role === "admin" ||
                currentMember?.role === "owner"
              }
              batchId={viewBatch.id}
              scope={
                currentMember?.role === "admin" ||
                currentMember?.role === "owner"
                  ? "tenant"
                  : "participant"
              }
              onClose={() => {
                setIsViewBatchModalOpen(false);
                setViewBatch(null);
              }}
              onSuccess={() => {
                transfers.refresh();
                refreshSummary();
                refreshDebtPairs();
                refreshSettlementBatches();
              }}
            />
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
