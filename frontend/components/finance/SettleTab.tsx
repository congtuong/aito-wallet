"use client";

import { memo, useCallback, useEffect, useMemo, useRef, useState } from "react";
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
  ArrowUpRight,
  ArrowDownLeft,
  Hourglass,
  Loader2,
  QrCode,
  Sparkles,
  User,
  Wallet,
} from "lucide-react";
import { EmptyState } from "@/components/ui/empty-state";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { SettlementQrModal } from "@/components/transactions/SettlementQrModal";
import { useLocale } from "@/lib/locale-context";
import { useAuth } from "@/lib/auth";
import { E } from "@/lib/motion/tokens";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import { memberApi, settlementApi, transferApi, formatVnd } from "@/lib/api";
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

// Settle tab — three stories side-by-side:
//   1. Metrics strip at top
//   2. Two equal panels: "Bạn nợ" (what you owe) / "Được nhận" (what's owed to you)
//   3. Active + completed settlement batches below
//
// Each panel is one screenful max; primary action lives in its own panel
// header so the user always knows what to do next.
export function SettleTab({ tenantId }: SettleTabProps) {
  const { user } = useAuth();
  const { t } = useLocale();
  const containerRef = useRef<HTMLDivElement>(null);

  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [summary, setSummary] = useState<DebtSummaryResponse | null>(null);
  const [summaryKey, setSummaryKey] = useState(0);

  const [debtPairs, setDebtPairs] = useState<DebtPair[]>([]);
  const [simplifiedDebts, setSimplifiedDebts] = useState<NetDebtPair[]>([]);
  const [settlementBatches, setSettlementBatches] = useState<
    SettlementBatchResponse[]
  >([]);

  const [settlementTarget, setSettlementTarget] = useState<DebtPair | null>(
    null,
  );
  const [isSettlementModalOpen, setIsSettlementModalOpen] = useState(false);
  const [viewBatch, setViewBatch] = useState<SettlementBatchResponse | null>(
    null,
  );
  const [isViewBatchModalOpen, setIsViewBatchModalOpen] = useState(false);
  const [isBulkCreating, setIsBulkCreating] = useState(false);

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

  const refreshSettlementBatches = useCallback(() => {
    settlementApi
      .list(tenantId, undefined, "participant")
      .then((data) => setSettlementBatches(data))
      .catch(() => {});
  }, [tenantId]);

  const refreshSimplifiedDebts = useCallback(() => {
    settlementApi
      .simplified(tenantId)
      .then((data) => setSimplifiedDebts(data))
      .catch(() => {});
  }, [tenantId]);

  useEffect(() => {
    if (currentMember) {
      refreshDebtPairs();
      refreshSettlementBatches();
      refreshSimplifiedDebts();
    }
  }, [currentMember, refreshDebtPairs, refreshSettlementBatches, refreshSimplifiedDebts]);

  // Panel 1 (BẠN NỢ): debt pairs — aggregated per counterparty, what currentMember owes.
  const owedByYou = debtPairs;
  const owedByYouTotal = useMemo(
    () => owedByYou.reduce((acc, p) => acc + p.remaining_amount, 0),
    [owedByYou],
  );

  // Panel 2 (ĐƯỢC NHẬN): simplified debts where currentMember is the recipient —
  // these are the net amounts other members owe them after accounting.
  const owedToYou = useMemo(
    () => simplifiedDebts.filter((p) => p.to_member_id === currentMember?.id),
    [simplifiedDebts, currentMember?.id],
  );
  const owedToYouTotal = useMemo(
    () => owedToYou.reduce((acc, p) => acc + p.net_amount, 0),
    [owedToYou],
  );

  // Batches split into active vs completed for the bottom row.
  const [batchFilter, setBatchFilter] = useState<"active" | "done">("active");
  const filteredBatches = useMemo(() => {
    return settlementBatches.filter((b) =>
      batchFilter === "active" ? b.status === "pending" : b.status !== "pending",
    );
  }, [settlementBatches, batchFilter]);
  const activeCount = useMemo(
    () => settlementBatches.filter((b) => b.status === "pending").length,
    [settlementBatches],
  );
  const doneCount = settlementBatches.length - activeCount;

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
        ease: E.expo,
      });
      gsap.from(".animate-panel", {
        y: 20,
        opacity: 0,
        duration: 0.6,
        delay: 0.15,
        ease: E.expo,
        stagger: 0.1,
      });
      gsap.from(".animate-batches", {
        y: 20,
        opacity: 0,
        duration: 0.6,
        delay: 0.3,
        ease: E.expo,
      });
    }, containerRef);
    return () => ctx.revert();
  }, [currentMember]);

  const getMemberName = (id: string) =>
    members.find((m) => m.id === id)?.name || t("debts.unknown");

  const awaitingCount =
    (summary?.progressing_count || 0) + (summary?.partially_paid_count || 0);

  return (
    <div ref={containerRef} className="space-y-4">
      {/* Header + primary CTA */}
      <div className="animate-summary flex flex-col md:flex-row md:items-end md:justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold tracking-tight">
            {t("settle.title")}
          </h2>
          <p className="text-sm text-muted-foreground">
            {t("settle.subtitle")}
          </p>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          {simplifiedDebts.length > 0 && currentMember && (
            <Button
              variant="default"
              size="sm"
              className="rounded-md h-9"
              onClick={() => handleBulkCreate("self")}
              disabled={isBulkCreating}
            >
              {isBulkCreating ? (
                <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" />
              ) : (
                <Sparkles className="mr-2 h-3.5 w-3.5" />
              )}
              {t("settle.cta.settleAllMine")}
            </Button>
          )}
          {(currentMember?.role === "admin" ||
            currentMember?.role === "owner") &&
            simplifiedDebts.length > 0 && (
              <Button
                variant="outline"
                size="sm"
                className="rounded-md h-9"
                onClick={() => handleBulkCreate("tenant")}
                disabled={isBulkCreating}
              >
                {t("settle.cta.settleAllTenant")}
              </Button>
            )}
        </div>
      </div>

      {/* Side-by-side panels */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Panel 1: BẠN NỞ */}
        <DebtPanel
          title={t("settle.panel.youOwe")}
          subtitle={t("settle.panel.youOweSubtitle")}
          tone="destructive"
          total={owedByYouTotal}
          emptyTitle={t("settle.panel.youOweEmpty")}
          emptyBody={t("settle.panel.youOweEmptyBody")}
          items={owedByYou.map((p) => ({
            key: p.to_member_id,
            name: p.to_member_name,
            meta: t("debts.settleAll.transfers", { count: p.transfer_count }),
            amount: p.remaining_amount,
            primaryLabel: t("debts.settleAll.settleBtn"),
            onPrimary: () => {
              setSettlementTarget(p);
              setIsSettlementModalOpen(true);
            },
          }))}
        />

        {/* Panel 2: ĐƯỢC NHẬN */}
        <DebtPanel
          title={t("settle.panel.owedToYou")}
          subtitle={t("settle.panel.owedToYouSubtitle")}
          tone="emerald"
          total={owedToYouTotal}
          emptyTitle={t("settle.panel.owedToYouEmpty")}
          emptyBody={t("settle.panel.owedToYouEmptyBody")}
          items={owedToYou.map((p) => ({
            key: p.from_member_id,
            name: p.from_member_name,
            meta: t("settle.panel.netDebt"),
            amount: p.net_amount,
            primaryLabel: t("debts.simplified.settleBtn"),
            onPrimary: () => {
              // Build a synthetic DebtPair so the existing modal can render.
              setSettlementTarget({
                from_member_id: p.from_member_id,
                to_member_id: p.to_member_id,
                to_member_name: p.from_member_name,
                total_amount: p.net_amount,
                paid_amount: 0,
                remaining_amount: p.net_amount,
                transfer_count: 1,
              });
              setIsSettlementModalOpen(true);
            },
          }))}
        />
      </div>

      {/* Metric strip — kept compact, not as the focus */}
      <div className="animate-summary grid grid-cols-3 gap-3 text-center">
        <MetricChip
          label={t("debts.summary.remainingDebt")}
          value={formatVnd(summary?.my_remaining_amount || 0)}
          tone="destructive"
          icon={<ArrowUpRight className="h-3.5 w-3.5" />}
        />
        <MetricChip
          label={t("debts.summary.credit")}
          value={formatVnd(summary?.my_credit || 0)}
          tone="emerald"
          icon={<ArrowDownLeft className="h-3.5 w-3.5" />}
        />
        <MetricChip
          label={t("debts.summary.awaitingVerification")}
          value={String(awaitingCount)}
          tone="amber"
          icon={<Hourglass className="h-3.5 w-3.5" />}
        />
      </div>

      {/* Active / Done batches */}
      <div className="animate-batches rounded-xl border border-border bg-card overflow-hidden">
        <div className="flex items-center justify-between gap-3 p-4 border-b border-border">
          <div className="flex items-center gap-2">
            <Wallet className="h-4 w-4 text-primary" />
            <h3 className="text-sm font-semibold tracking-tight">
              {t("settlement.tab.title")}
            </h3>
          </div>
          <div className="inline-flex items-center gap-1 p-1 rounded-lg border border-border bg-muted/40">
            <FilterChip
              active={batchFilter === "active"}
              label={t("settle.batches.active", { count: activeCount })}
              onClick={() => setBatchFilter("active")}
            />
            <FilterChip
              active={batchFilter === "done"}
              label={t("settle.batches.done", { count: doneCount })}
              onClick={() => setBatchFilter("done")}
            />
          </div>
        </div>

        <div className="p-4 space-y-2">
          {filteredBatches.length === 0 ? (
            <EmptyState
              title={
                batchFilter === "active"
                  ? t("settlement.tab.empty")
                  : t("settle.batches.doneEmpty")
              }
              body={
                batchFilter === "active"
                  ? t("settlement.tab.emptyBody")
                  : t("settle.batches.doneEmptyBody")
              }
              icon={<Wallet className="h-7 w-7" />}
            />
          ) : (
            filteredBatches.map((batch) => {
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
                          <p className="font-semibold text-primary mt-1 tabular-nums">
                            {batch.status === "pending"
                              ? formatVnd(batch.remaining_amount)
                              : formatVnd(batch.paid_amount)}
                          </p>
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
      </div>

      {/* Modals */}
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

function DebtPanel({
  title,
  subtitle,
  tone,
  total,
  items,
  emptyTitle,
  emptyBody,
}: {
  title: string;
  subtitle: string;
  tone: "destructive" | "emerald";
  total: number;
  items: Array<{
    key: string;
    name: string;
    meta: string;
    amount: number;
    primaryLabel: string;
    onPrimary: () => void;
  }>;
  emptyTitle: string;
  emptyBody: string;
}) {
  const empty = items.length === 0;
  const toneClasses = {
    destructive: {
      icon: "bg-destructive/10 text-destructive",
      amount: "text-destructive",
    },
    emerald: {
      icon: "bg-emerald-500/10 text-emerald-600",
      amount: "text-emerald-600",
    },
  }[tone];

  return (
    <Card className="animate-panel rounded-xl border border-border bg-card overflow-hidden">
      <CardHeader className="pb-3 border-b border-border bg-muted/30">
        <div className="flex items-center justify-between gap-3">
          <div className="min-w-0">
            <CardTitle className="text-sm font-semibold tracking-tight">
              {title}
            </CardTitle>
            <CardDescription className="text-xs text-muted-foreground mt-0.5">
              {subtitle}
            </CardDescription>
          </div>
          <div className="text-right shrink-0">
            <p className={`text-2xl font-semibold tabular-nums ${toneClasses.amount}`}>
              {empty ? "—" : formatVnd(total)}
            </p>
            <p className="text-[10px] uppercase tracking-wider text-muted-foreground">
              {items.length} {items.length === 1 ? "entry" : "entries"}
            </p>
          </div>
        </div>
      </CardHeader>
      <CardContent className="p-3 space-y-2 max-h-[40vh] overflow-y-auto custom-scrollbar">
        {empty ? (
          <EmptyState
            title={emptyTitle}
            body={emptyBody}
            icon={<User className="h-7 w-7" />}
          />
        ) : (
          items.map((it) => (
            <div
              key={it.key}
              className="flex items-center justify-between gap-3 rounded-lg border border-border bg-card p-3 hover:border-primary/40 transition-colors"
            >
              <div className="flex items-center gap-3 min-w-0">
                <div
                  className={`h-9 w-9 rounded-lg flex items-center justify-center shrink-0 ${toneClasses.icon}`}
                >
                  <User className="h-4 w-4" />
                </div>
                <div className="min-w-0">
                  <p className="font-medium truncate">{it.name}</p>
                  <p className="text-xs text-muted-foreground">{it.meta}</p>
                </div>
              </div>
              <div className="flex items-center gap-3 shrink-0">
                <p className={`font-semibold tabular-nums ${toneClasses.amount}`}>
                  {formatVnd(it.amount)}
                </p>
                <Button
                  size="sm"
                  className="h-8 rounded-md"
                  onClick={it.onPrimary}
                >
                  <QrCode className="mr-1 h-3.5 w-3.5" />
                  {it.primaryLabel}
                </Button>
              </div>
            </div>
          ))
        )}
      </CardContent>
    </Card>
  );
}

// Memoized so the dashboard can re-render without re-painting every chip.
// Props are scalars (string/number/node identity) — stable equality is cheap.
const MetricChip = memo(function MetricChip({
  label,
  value,
  tone,
  icon,
}: {
  label: string;
  value: string;
  tone: "destructive" | "emerald" | "amber";
  icon: React.ReactNode;
}) {
  const toneClasses = {
    destructive: "text-destructive",
    emerald: "text-emerald-600",
    amber: "text-amber-600",
  }[tone];
  return (
    <div className="flex flex-col items-center gap-1 rounded-lg border border-border bg-card p-3">
      <div className={`flex items-center gap-1 text-[10px] uppercase tracking-wider text-muted-foreground ${toneClasses}`}>
        {icon}
        {label}
      </div>
      <p className={`text-sm font-semibold tabular-nums ${toneClasses}`}>{value}</p>
    </div>
  );
});

function FilterChip({
  active,
  label,
  onClick,
}: {
  active: boolean;
  label: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`px-3 py-1 rounded-md text-xs font-medium transition-colors whitespace-nowrap ${
        active
          ? "bg-card text-foreground shadow-sm"
          : "text-muted-foreground hover:text-foreground"
      }`}
    >
      {label}
    </button>
  );
}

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
