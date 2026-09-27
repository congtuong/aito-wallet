"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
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
import {
  ArrowRight,
  Loader2,
  QrCode,
  Wallet,
  User,
  ArrowDownLeft,
  ArrowUpRight,
  Sparkles,
} from "lucide-react";
import { EmptyState } from "@/components/ui/empty-state";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { SettlementQrModal } from "@/components/transactions/SettlementQrModal";
import { usePaginatedData } from "@/lib/hooks/use-paginated-data";
import { useLocale } from "@/lib/locale-context";
import { useAuth } from "@/lib/auth";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import { memberApi, settlementApi, formatVnd } from "@/lib/api";
import { statusLabel, statusTone } from "@/lib/finance-status";
import type {
  DebtPair,
  DebtSummaryResponse,
  MemberResponse,
  NetDebtPair,
  SettlementBatchResponse,
} from "@/lib/types";

interface SettleTabProps {
  tenantId: string;
}

// Settle tab is now settlement-only. Peer-to-peer transfer reconciliation lives
// in the Activity tab under the "Transfers" filter — keeping this surface
// focused on resolution: see what you owe / are owed, batch it into settlements,
// track the batches until they're paid.
export function SettleTab({ tenantId }: SettleTabProps) {
  const { user } = useAuth();
  const { t } = useLocale();
  const containerRef = useRef<HTMLDivElement>(null);

  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [summary, setSummary] = useState<DebtSummaryResponse | null>(null);
  const [summaryKey, setSummaryKey] = useState(0);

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

  const refreshSummary = useCallback(() => setSummaryKey((k) => k + 1), []);

  useEffect(() => {
    let cancelled = false;
    transferApiSafeSummary(tenantId).then((data) => {
      if (!cancelled) setSummary(data);
    });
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
    if (currentMember) refreshSettlementBatches();
  }, [currentMember, refreshSettlementBatches]);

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
    if (hasAnimated.current || !currentMember) return;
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
        delay: 0.15,
        ease: "power3.out",
      });
    }, containerRef);
    return () => ctx.revert();
  }, [currentMember]);

  const getMemberName = (id: string) =>
    members.find((m) => m.id === id)?.name || t("debts.unknown");

  return (
    <div ref={containerRef} className="space-y-4">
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
            <p className="text-xs text-muted-foreground flex items-center gap-1">
              <ArrowUpRight className="h-3 w-3" />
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
            <p className="text-xs text-muted-foreground flex items-center gap-1">
              <ArrowDownLeft className="h-3 w-3" />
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

      {/* Quick action: bulk create */}
      {simplifiedDebts.length > 0 && (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-border bg-muted/30 p-3 animate-list">
          <div className="min-w-0">
            <p className="text-sm font-medium flex items-center gap-1.5">
              <Sparkles className="h-3.5 w-3.5 text-primary" />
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
                    <p className="font-semibold text-primary tabular-nums">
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
                    <p className="font-semibold text-primary tabular-nums">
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

      {/* Settlement batches */}
      <div className="space-y-2 animate-list">
        <div className="flex items-center gap-2">
          <Wallet className="h-4 w-4 text-primary" />
          <h3 className="text-sm font-semibold tracking-tight">
            {t("settlement.tab.title")}
          </h3>
        </div>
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

      {/* Settlement modal */}
      <SettlementDialog
        open={isSettlementModalOpen}
        onOpenChange={setIsSettlementModalOpen}
        tenantId={tenantId}
        target={settlementTarget}
        currentMember={currentMember}
        onClose={() => setSettlementTarget(null)}
        onSuccess={() => {
          refreshSettlementBatches();
          refreshDebtPairs();
          refreshSimplifiedDebts();
        }}
      />

      <SettlementDialog
        open={isViewBatchModalOpen}
        onOpenChange={setIsViewBatchModalOpen}
        tenantId={tenantId}
        batch={viewBatch}
        members={members}
        currentMember={currentMember}
        onClose={() => setViewBatch(null)}
        onSuccess={() => {
          refreshSettlementBatches();
          refreshDebtPairs();
          refreshSimplifiedDebts();
        }}
      />
    </div>
  );
}

// Reused dialog wrapper for both "create settlement" and "view existing batch"
// flows. Avoids two near-identical dialog blocks.
function SettlementDialog({
  open,
  onOpenChange,
  tenantId,
  target,
  batch,
  members,
  currentMember,
  onClose,
  onSuccess,
}: {
  open: boolean;
  onOpenChange: (v: boolean) => void;
  tenantId: string;
  target?: DebtPair | null;
  batch?: SettlementBatchResponse | null;
  members?: MemberResponse[];
  currentMember: ReturnType<typeof findCurrentTenantMember>;
  onClose: () => void;
  onSuccess: () => void;
}) {
  const { t } = useLocale();
  const subject = target ?? batch;
  if (!subject) return null;
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-md p-0 overflow-hidden">
        {target && (
          <SettlementQrModal
            tenantId={tenantId}
            toMemberId={target.to_member_id}
            toMemberName={target.to_member_name}
            totalAmount={target.total_amount}
            transferCount={target.transfer_count}
            isCreditor={
              currentMember?.id === target.to_member_id ||
              currentMember?.role === "admin" ||
              currentMember?.role === "owner"
            }
            isDebtor={
              !!target.from_member_id &&
              (currentMember?.id === target.from_member_id ||
                currentMember?.role === "admin" ||
                currentMember?.role === "owner")
            }
            fromMemberId={target.from_member_id ?? undefined}
            onClose={() => {
              onOpenChange(false);
              onClose();
            }}
            onSuccess={onSuccess}
          />
        )}
        {batch && members && (
          <SettlementQrModal
            tenantId={tenantId}
            toMemberId={batch.to_member_id}
            toMemberName={
              batch.to_member_name ||
              members.find((m) => m.id === batch.to_member_id)?.name ||
              t("debts.unknown")
            }
            totalAmount={batch.remaining_amount}
            transferCount={batch.transfer_count}
            isCreditor={
              currentMember?.id === batch.to_member_id ||
              currentMember?.role === "admin" ||
              currentMember?.role === "owner"
            }
            isDebtor={
              currentMember?.id === batch.from_member_id ||
              currentMember?.role === "admin" ||
              currentMember?.role === "owner"
            }
            batchId={batch.id}
            scope={
              currentMember?.role === "admin" ||
              currentMember?.role === "owner"
                ? "tenant"
                : "participant"
            }
            onClose={() => {
              onOpenChange(false);
              onClose();
            }}
            onSuccess={onSuccess}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}

// Local helper to keep the summary effect declarative. Wraps the API call so we
// can mock it cleanly in tests without going through the whole usePaginatedData
// pipeline (transfers are owned by the Activity tab now).
async function transferApiSafeSummary(
  tenantId: string,
): Promise<DebtSummaryResponse | null> {
  try {
    const { transferApi } = await import("@/lib/api");
    return await transferApi.debtSummary(tenantId);
  } catch {
    return null;
  }
}
