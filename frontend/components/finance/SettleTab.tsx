"use client";

import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import gsap from "gsap";
import { toast } from "sonner";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import {
  ArrowRight,
  CheckCircle2,
  Loader2,
  QrCode,
  Trash2,
  User,
  Wallet,
} from "lucide-react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { SimpleTransferQrModal } from "@/components/transactions/SimpleTransferQrModal";
import { SettlementQrModal } from "@/components/transactions/SettlementQrModal";
import { PaginationControls } from "@/components/ui/pagination-controls";
import { usePaginatedData } from "@/lib/hooks/use-paginated-data";
import { useLocale } from "@/lib/locale-context";
import { useAuth } from "@/lib/auth";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import {
  memberApi,
  paymentApi,
  settlementApi,
  transferApi,
  formatVnd,
} from "@/lib/api";
import { statusLabel, statusTone } from "@/lib/finance-status";
import type {
  DebtPair,
  DebtSummaryResponse,
  MemberResponse,
  NetDebtPair,
  SettlementBatchResponse,
  TransferResponse,
} from "@/lib/types";

interface SettleTabProps {
  tenantId: string;
}

type SubView = "debts" | "settlements";

export function SettleTab({ tenantId }: SettleTabProps) {
  const { user } = useAuth();
  const { t } = useLocale();
  const containerRef = useRef<HTMLDivElement>(null);

  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [activeStatus, setActiveStatus] = useState("");
  const [subView, setSubView] = useState<SubView>("debts");
  const [summary, setSummary] = useState<DebtSummaryResponse | null>(null);
  const [summaryKey, setSummaryKey] = useState(0);

  const [selectedTransferId, setSelectedTransferId] = useState<string | null>(
    null,
  );
  const [isQrModalOpen, setIsQrModalOpen] = useState(false);
  const [isApproving, setIsApproving] = useState<string | null>(null);
  const [deletingTransferId, setDeletingTransferId] = useState<string | null>(
    null,
  );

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
    ],
    [t],
  );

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
    if (subView === "settlements" && currentMember) {
      refreshSettlementBatches();
    }
  }, [subView, currentMember, refreshSettlementBatches]);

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
          ? t("settlement.bulkCreateSelfSuccess")
          : t("settlement.bulkCreateTenantSuccess"),
      );
      if (batches.length > 0) {
        refreshSettlementBatches();
        refreshSimplifiedDebts();
        refreshDebtPairs();
        setSubView("settlements");
      }
    } catch (error) {
      console.error(error);
      toast.error(t("settlement.bulkCreateFailed"));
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
      gsap.from(".animate-summary", {
        y: 20,
        opacity: 0,
        duration: 0.6,
        ease: "power3.out",
      });
      gsap.from(".animate-list", {
        y: 20,
        opacity: 0,
        duration: 0.6,
        delay: 0.2,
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

  const confirmDeleteTransfer = async () => {
    if (!deletingTransferId) return;
    const id = deletingTransferId;
    try {
      await transferApi.delete(tenantId, id);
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
      setDeletingTransferId(null);
    }
  };

  const getMemberName = (id: string) =>
    members.find((m) => m.id === id)?.name || t("debts.unknown");

  const debtCountSummary = useMemo(() => {
    const items = transfers.items;
    const open = items.filter((d) => d.status !== "completed").length;
    return { total: items.length, open };
  }, [transfers.items]);

  return (
    <div ref={containerRef} className="space-y-4">
      {/* Sub-view toggle: Debts | Settlements */}
      <div className="flex items-center gap-1 p-1 rounded-xl border border-border bg-muted/40 w-full sm:w-fit">
        <button
          type="button"
          onClick={() => setSubView("debts")}
          className={`flex-1 sm:flex-none px-3 py-1.5 rounded-md text-sm font-medium transition-colors ${
            subView === "debts"
              ? "bg-card text-foreground shadow-sm"
              : "text-muted-foreground hover:text-foreground"
          }`}
        >
          {t("debts.tabs.all")}
        </button>
        <button
          type="button"
          onClick={() => setSubView("settlements")}
          className={`flex-1 sm:flex-none px-3 py-1.5 rounded-md text-sm font-medium transition-colors ${
            subView === "settlements"
              ? "bg-card text-foreground shadow-sm"
              : "text-muted-foreground hover:text-foreground"
          }`}
        >
          {t("settlement.tab.title")}
        </button>
      </div>

      {subView === "debts" && (
        <>
          {/* Summary Cards */}
          <div className="animate-summary grid grid-cols-1 md:grid-cols-3 gap-4">
            <Card className="rounded-xl border border-border bg-card">
              <CardHeader className="pb-2">
                <CardDescription className="text-xs font-medium text-muted-foreground">
                  {t("debts.summary.remainingDebt")}
                </CardDescription>
                <CardTitle className="text-2xl font-semibold text-destructive">
                  {formatVnd(summary?.my_remaining_amount || 0)}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-xs text-muted-foreground">
                  {(summary?.my_remaining_amount || 0) > 0
                    ? t("debts.summary.haveDebt")
                    : t("debts.summary.clear")}
                </p>
              </CardContent>
            </Card>

            <Card className="rounded-xl border border-border bg-card">
              <CardHeader className="pb-2">
                <CardDescription className="text-xs font-medium text-muted-foreground">
                  {t("debts.summary.credit")}
                </CardDescription>
                <CardTitle className="text-2xl font-semibold text-emerald-600">
                  {formatVnd(summary?.my_credit || 0)}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-xs text-muted-foreground">
                  {(summary?.my_credit || 0) > 0
                    ? t("debts.summary.creditAvailable")
                    : t("debts.summary.noCredit")}
                </p>
              </CardContent>
            </Card>

            <Card className="rounded-xl border border-border bg-card">
              <CardHeader className="pb-2">
                <CardDescription className="text-xs font-medium text-muted-foreground">
                  {t("debts.summary.awaitingVerification")}
                </CardDescription>
                <CardTitle className="text-2xl font-semibold">
                  {`${(summary?.progressing_count || 0) + (summary?.partially_paid_count || 0)}`}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-xs text-muted-foreground">
                  {t("debts.summary.reviewing")}
                </p>
              </CardContent>
            </Card>
          </div>

          {/* Search + status filter */}
          <div className="flex items-center justify-between gap-3 flex-wrap">
            <Input
              placeholder={t("debts.searchPlaceholder")}
              className="h-9 rounded-lg border-border bg-card w-full md:max-w-xs"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
            <div className="flex items-center gap-1.5 flex-wrap">
              {statusTabs.map((tab) => (
                <Button
                  key={tab.value}
                  variant={activeStatus === tab.value ? "default" : "outline"}
                  size="sm"
                  className={`rounded-md h-8 text-xs ${
                    activeStatus === tab.value
                      ? ""
                      : "border-border hover:bg-muted"
                  }`}
                  onClick={() => setActiveStatus(tab.value)}
                >
                  {tab.label}
                </Button>
              ))}
            </div>
          </div>

          {/* Simplified debts action bar */}
          {simplifiedDebts.length > 0 && (
            <div className="flex items-center justify-between gap-3 rounded-xl border border-border bg-muted/30 p-3">
              <div className="min-w-0">
                <p className="text-sm font-medium">
                  {t("debts.simplified.title")}
                </p>
                <p className="text-xs text-muted-foreground">
                  {t("debts.simplified.subtitle")}
                </p>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <Button
                  variant="outline"
                  size="sm"
                  className="rounded-md h-8"
                  onClick={() => handleBulkCreate("self")}
                  disabled={isBulkCreating}
                >
                  {isBulkCreating ? (
                    <Loader2 className="mr-2 h-3 w-3 animate-spin" />
                  ) : null}
                  {t("debts.simplified.bulkCreateSelf")}
                </Button>
                {(currentMember?.role === "admin" ||
                  currentMember?.role === "owner") && (
                  <Button
                    variant="outline"
                    size="sm"
                    className="rounded-md h-8"
                    onClick={() => handleBulkCreate("tenant")}
                    disabled={isBulkCreating}
                  >
                    {t("debts.simplified.bulkCreateTenant")}
                  </Button>
                )}
              </div>
            </div>
          )}

          {/* Debt pairs (settle-all) */}
          {debtPairs.length > 0 && (
            <div className="space-y-2 animate-list">
              <div className="flex items-center gap-2">
                <Wallet className="h-4 w-4 text-primary" />
                <h3 className="text-sm font-semibold tracking-tight">
                  {t("debts.settleAll.title")}
                </h3>
              </div>
              {debtPairs.map((pair) => (
                <Card
                  key={pair.to_member_id}
                  className="hover:border-primary/40 transition-colors rounded-xl border-border bg-card"
                >
                  <CardContent className="p-3">
                    <div className="flex items-center justify-between gap-3">
                      <div className="flex items-center gap-3 min-w-0">
                        <div className="h-9 w-9 rounded-lg bg-primary/10 flex items-center justify-center shrink-0">
                          <User className="h-4 w-4 text-primary" />
                        </div>
                        <div className="min-w-0">
                          <p className="font-medium truncate">
                            {pair.to_member_name}
                          </p>
                          <p className="text-xs text-muted-foreground">
                            {t("debts.settleAll.transfers", {
                              count: pair.transfer_count,
                            })}
                          </p>
                        </div>
                      </div>
                      <div className="flex items-center gap-3 shrink-0">
                        <p className="font-semibold text-primary">
                          {formatVnd(pair.remaining_amount)}
                        </p>
                        <Button
                          className="h-9 rounded-lg"
                          onClick={() => {
                            setSettlementTarget(pair);
                            setIsSettlementModalOpen(true);
                          }}
                        >
                          <QrCode className="mr-2 h-4 w-4" />
                          {t("debts.settleAll.settleBtn")}
                        </Button>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}

          {/* Simplified net debts */}
          {simplifiedDebts.length > 0 && (
            <div className="space-y-2 animate-list">
              {simplifiedDebts.map((pair) => (
                <Card
                  key={`${pair.from_member_id}-${pair.to_member_id}`}
                  className="hover:border-primary/40 transition-colors rounded-xl border-border bg-card"
                >
                  <CardContent className="p-3">
                    <div className="flex items-center justify-between gap-3">
                      <div className="flex items-center gap-3 min-w-0">
                        <div className="min-w-0">
                          <p className="text-xs text-muted-foreground leading-none mb-0.5">
                            {t("settlement.tab.from")}
                          </p>
                          <p className="font-medium truncate">
                            {pair.from_member_name}
                          </p>
                        </div>
                        <ArrowRight className="h-4 w-4 text-muted-foreground shrink-0" />
                        <div className="min-w-0">
                          <p className="text-xs text-muted-foreground leading-none mb-0.5">
                            {t("settlement.tab.to")}
                          </p>
                          <p className="font-medium truncate">
                            {pair.to_member_name}
                          </p>
                        </div>
                      </div>
                      <div className="flex items-center gap-3 shrink-0">
                        <p className="font-semibold text-primary">
                          {formatVnd(pair.net_amount)}
                        </p>
                        {(pair.from_member_id === currentMember?.id ||
                          currentMember?.role === "admin" ||
                          currentMember?.role === "owner") && (
                          <Button
                            className="h-9 rounded-lg"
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
                            <QrCode className="mr-2 h-4 w-4" />
                            {t("debts.simplified.settleBtn")}
                          </Button>
                        )}
                      </div>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}

          {/* Debt list summary line */}
          {transfers.items.length > 0 && (
            <div className="flex items-center gap-3 text-xs text-muted-foreground">
              <span>
                {t("debts.summary.count", { count: debtCountSummary.total })}
              </span>
              {debtCountSummary.open > 0 && (
                <>
                  <span className="h-3 w-px bg-border" />
                  <span className="text-amber-600 dark:text-amber-400 font-medium">
                    {t("debts.summary.openCount", {
                      count: debtCountSummary.open,
                    })}
                  </span>
                </>
              )}
            </div>
          )}

          {/* Transfer list */}
          <div
            key={transfers.page}
            className="animate-list max-h-[60vh] overflow-y-auto custom-scrollbar space-y-2"
          >
            {transfers.items.length === 0 ? (
              <EmptyState
                title={t("debts.empty.title")}
                body={
                  activeStatus
                    ? t("debts.empty.byStatus", { status: activeStatus })
                    : t("debts.empty.none")
                }
                icon={<CheckCircle2 className="h-7 w-7" />}
              />
            ) : (
              transfers.items.map((debt) => {
                const tone = statusTone(debt.status, "transfer");
                return (
                  <Card
                    key={debt.id}
                    className="hover:border-primary/40 transition-colors rounded-xl border-border overflow-hidden bg-card"
                  >
                    <CardContent className="p-0">
                      <div className="flex items-center justify-between p-3 gap-3">
                        <div className="flex items-center gap-3 min-w-0">
                          <div className="h-9 w-9 rounded-lg bg-muted flex items-center justify-center shrink-0">
                            <User className="h-4 w-4 text-muted-foreground" />
                          </div>
                          <div className="min-w-0">
                            <p className="text-xs text-muted-foreground leading-none mb-0.5">
                              {t("debts.labels.debtor")}
                            </p>
                            <p className="font-medium truncate">
                              {debt.from_member_id
                                ? getMemberName(debt.from_member_id)
                                : t("debts.system")}
                            </p>
                          </div>
                          <ArrowRight className="h-4 w-4 text-muted-foreground shrink-0" />
                          <div className="min-w-0">
                            <p className="text-xs text-muted-foreground leading-none mb-0.5">
                              {t("debts.labels.creditor")}
                            </p>
                            <p className="font-medium truncate">
                              {getMemberName(debt.to_member_id)}
                            </p>
                          </div>
                        </div>
                        <div className="flex items-center gap-3 shrink-0">
                          <div className="text-right">
                            <p className="font-semibold text-primary tabular-nums">
                              {formatVnd(debt.remaining_amount)}
                            </p>
                            <div className="flex items-center justify-end gap-2 mt-1">
                              <Badge
                                variant="outline"
                                className={`text-[10px] px-1.5 py-0 h-4 rounded-sm ${tone}`}
                              >
                                {statusLabel(debt.status, "transfer")}
                              </Badge>
                              {debt.paid_amount > 0 && (
                                <span className="text-xs text-muted-foreground truncate max-w-[120px]">
                                  {t("settlement.qr.alreadyPaid", {
                                    amount: formatVnd(debt.paid_amount),
                                  })}
                                </span>
                              )}
                              {!debt.paid_amount && (
                                <span className="text-xs text-muted-foreground truncate max-w-[120px]">
                                  {debt.description ||
                                    t("debts.description.default")}
                                </span>
                              )}
                            </div>
                          </div>
                          <div className="flex items-center gap-1">
                            {debt.status === "progressing" &&
                              (currentMember?.id === debt.to_member_id ||
                                currentMember?.role === "admin" ||
                                currentMember?.role === "owner") && (
                                <Button
                                  size="sm"
                                  className="rounded-md h-8 px-2 text-xs bg-emerald-600 text-white"
                                  onClick={() => handleApprove(debt.id)}
                                  disabled={isApproving === debt.id}
                                >
                                  {isApproving === debt.id ? (
                                    <Loader2 className="h-3 w-3 animate-spin" />
                                  ) : (
                                    <CheckCircle2 className="h-3 w-3" />
                                  )}
                                  <span className="ml-1 hidden md:inline">
                                    {t("debts.actions.approve")}
                                  </span>
                                </Button>
                              )}
                            {debt.status !== "completed" && (
                              <Button
                                size="sm"
                                className="h-8 rounded-md"
                                onClick={() => {
                                  setSelectedTransferId(debt.id);
                                  setIsQrModalOpen(true);
                                }}
                                disabled={
                                  debt.status === "progressing" &&
                                  currentMember?.id === debt.from_member_id
                                }
                              >
                                <QrCode className="h-3 w-3 md:mr-1" />
                                <span className="hidden md:inline">
                                  {debt.status === "progressing" &&
                                  currentMember?.id === debt.from_member_id
                                    ? t("debts.actions.awaitingReview")
                                    : t("debts.actions.settle")}
                                </span>
                              </Button>
                            )}
                            {(currentMember?.role === "admin" ||
                              currentMember?.role === "owner") && (
                              <Button
                                variant="ghost"
                                size="icon"
                                className="h-8 w-8 rounded-md hover:text-destructive"
                                onClick={() => setDeletingTransferId(debt.id)}
                                title={t("common.delete")}
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </Button>
                            )}
                          </div>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                );
              })
            )}
          </div>
          {transfers.items.length > 0 && (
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

      {subView === "settlements" && (
        <div className="space-y-3 animate-list">
          {settlementBatches.length === 0 ? (
            <EmptyState
              title={t("settlement.tab.empty")}
              body={t("settlement.tab.emptyBody")}
              icon={<Wallet className="h-7 w-7" />}
            />
          ) : (
            settlementBatches.map((batch) => {
              const tone = statusTone(batch.status, "batch");
              return (
                <Card
                  key={batch.id}
                  className="hover:border-primary/40 transition-colors rounded-xl border-border bg-card"
                >
                  <CardContent className="p-3">
                    <div className="flex items-center justify-between gap-3">
                      <div className="flex items-center gap-3 min-w-0">
                        <div className="min-w-0">
                          <p className="text-xs text-muted-foreground leading-none mb-0.5">
                            {t("settlement.tab.from")}
                          </p>
                          <p className="font-medium truncate">
                            {batch.from_member_name ||
                              getMemberName(batch.from_member_id)}
                          </p>
                        </div>
                        <ArrowRight className="h-4 w-4 text-muted-foreground shrink-0" />
                        <div className="min-w-0">
                          <p className="text-xs text-muted-foreground leading-none mb-0.5">
                            {t("settlement.tab.to")}
                          </p>
                          <p className="font-medium truncate">
                            {batch.to_member_name ||
                              getMemberName(batch.to_member_id)}
                          </p>
                        </div>
                      </div>
                      <div className="flex items-center gap-3 shrink-0">
                        <div className="text-right">
                          <Badge
                            variant="outline"
                            className={`text-[10px] px-1.5 py-0 h-4 rounded-sm ${tone}`}
                          >
                            {statusLabel(batch.status, "batch")}
                          </Badge>
                          {batch.status === "pending" ? (
                            <div className="mt-1">
                              <p className="font-semibold text-primary tabular-nums">
                                {formatVnd(batch.remaining_amount)}
                              </p>
                              {batch.paid_amount > 0 && (
                                <p className="text-xs text-muted-foreground">
                                  {t("settlement.qr.alreadyPaid", {
                                    amount: formatVnd(batch.paid_amount),
                                  })}
                                </p>
                              )}
                            </div>
                          ) : (
                            <p className="font-semibold text-primary mt-1 tabular-nums">
                              {formatVnd(batch.paid_amount)}
                            </p>
                          )}
                        </div>
                        <Button
                          className="h-9 rounded-lg"
                          onClick={() => {
                            setViewBatch(batch);
                            setIsViewBatchModalOpen(true);
                          }}
                        >
                          {t("settlement.tab.viewBatch")}
                        </Button>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              );
            })
          )}
        </div>
      )}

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

      <Dialog
        open={isSettlementModalOpen}
        onOpenChange={setIsSettlementModalOpen}
      >
        <DialogContent className="max-w-md p-0 overflow-hidden">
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

      <Dialog
        open={isViewBatchModalOpen}
        onOpenChange={setIsViewBatchModalOpen}
      >
        <DialogContent className="max-w-md p-0 overflow-hidden">
          {viewBatch && (
            <SettlementQrModal
              tenantId={tenantId}
              toMemberId={viewBatch.to_member_id}
              toMemberName={
                viewBatch.to_member_name || getMemberName(viewBatch.to_member_id)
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

      {/* Delete confirmation */}
      <Dialog
        open={deletingTransferId !== null}
        onOpenChange={(o) => !o && setDeletingTransferId(null)}
      >
        <DialogContent className="max-w-sm rounded-xl">
          <DialogHeader>
            <DialogTitle>{t("transactions.confirmDeleteTitle")}</DialogTitle>
            <DialogDescription>
              {t("transactions.confirmDelete")}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="gap-2">
            <Button
              variant="outline"
              className="rounded-md"
              onClick={() => setDeletingTransferId(null)}
            >
              {t("common.cancel")}
            </Button>
            <Button
              variant="destructive"
              className="rounded-md"
              onClick={confirmDeleteTransfer}
            >
              {t("common.delete")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
