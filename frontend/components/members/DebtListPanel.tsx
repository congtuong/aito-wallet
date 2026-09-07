"use client";

import { useEffect, useState } from "react";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetDescription,
} from "@/components/ui/sheet";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { settlementApi, formatVnd } from "@/lib/api";
import type { AllPairsResponse, DebtPair, TransferInPair } from "@/lib/types";
import { useLocale } from "@/lib/locale-context";
import {
  ArrowUpRight,
  ArrowDownLeft,
  Loader2,
  QrCode,
  Receipt,
  ChevronDown,
  ChevronRight,
  Calendar,
  CheckCircle2,
  CircleDashed,
} from "lucide-react";
import { toast } from "sonner";
import { SettlementQrModal } from "@/components/transactions/SettlementQrModal";

interface DebtListPanelProps {
  tenantId: string;
  memberId: string | null;
  memberName?: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function DebtListPanel({
  tenantId,
  memberId,
  memberName,
  open,
  onOpenChange,
}: DebtListPanelProps) {
  const { t } = useLocale();
  const [data, setData] = useState<AllPairsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // QR modal state for "I owe" settle action
  const [settleOpen, setSettleOpen] = useState(false);
  const [settlePair, setSettlePair] = useState<DebtPair | null>(null);

  const fetchData = async (id: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await settlementApi.allPairs(tenantId, id);
      setData(res);
    } catch (err: unknown) {
      const message =
        (err as { message?: string })?.message || "Failed to load debts";
      setError(message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!open || !memberId) {
      setData(null);
      setError(null);
      return;
    }
    fetchData(memberId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, tenantId, memberId]);

  const totalOwed = data?.owed.reduce((sum, p) => sum + p.remaining_amount, 0) ?? 0;
  const totalOwedBy = data?.owed_by.reduce((sum, p) => sum + p.remaining_amount, 0) ?? 0;
  const net = totalOwedBy - totalOwed;

  const handleSettle = (pair: DebtPair) => {
    setSettlePair(pair);
    setSettleOpen(true);
  };

  const handleSettleSuccess = () => {
    setSettleOpen(false);
    setSettlePair(null);
    toast.success(t("debts.settleSuccess") || "Settlement recorded");
    if (memberId) fetchData(memberId);
  };

  const handleSettleAll = async () => {
    // Bulk-create settlement batches for every "I owe" pair. scope=self groups
    // this member's outstanding debts; backend returns QR responses per pair.
    if (!data || data.owed.length === 0) return;
    if (
      !confirm(
        t("debts.confirmSettleAll") ||
        "Create a settlement batch covering all your outstanding debts?",
      )
    ) {
      return;
    }
    try {
      const results = await settlementApi.bulkCreate(tenantId, { scope: "self" });
      toast.success(
        t("debts.bulkSettleCreated", { count: results.length }) ||
          `Created ${results.length} settlement batch(es)`,
      );
      if (memberId) fetchData(memberId);
    } catch (err) {
      console.error(err);
      toast.error(
        (err as { message?: string })?.message ||
          t("debts.bulkSettleFailed") ||
          "Failed to create batch",
      );
    }
  };

  return (
    <>
      <Sheet open={open} onOpenChange={onOpenChange}>
        <SheetContent
          side="right"
          showCloseButton
          className="data-[side=right]:w-full data-[side=right]:sm:max-w-2xl data-[side=right]:md:max-w-3xl data-[side=right]:xl:max-w-[90rem] p-0 flex flex-col"
        >
          <SheetHeader className="p-6 border-b border-border bg-card/40">
            <SheetTitle className="text-xl font-semibold flex items-center gap-2">
              <Receipt className="h-5 w-5 text-primary" />
              {t("debts.panelTitle") || "Debt pairs"}
              {memberName && (
                <span className="text-muted-foreground font-normal">
                  · {memberName}
                </span>
              )}
            </SheetTitle>
            <SheetDescription>
              {t("debts.panelSubtitle") ||
                "All outstanding debt pairs involving this member, broken out by counterparty."}
            </SheetDescription>
            {!loading && data && (
              <div className="grid grid-cols-3 gap-3 pt-4">
                <SummaryTile
                  label={t("debts.iOwe") || "I owe"}
                  amount={totalOwed}
                  tone="destructive"
                  icon={<ArrowUpRight className="h-4 w-4" />}
                />
                <SummaryTile
                  label={t("debts.owedToMe") || "Owed to me"}
                  amount={totalOwedBy}
                  tone="emerald"
                  icon={<ArrowDownLeft className="h-4 w-4" />}
                />
                <SummaryTile
                  label={t("debts.netPosition") || "Net"}
                  amount={net}
                  tone={net >= 0 ? "emerald" : "destructive"}
                  icon={null}
                />
              </div>
            )}
          </SheetHeader>

          <div className="flex-1 overflow-y-auto p-6 space-y-6 custom-scrollbar">
            {loading ? (
              <div className="flex flex-col items-center justify-center py-16 gap-3">
                <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
                <p className="text-sm text-muted-foreground">
                  {t("common.loading") || "Loading..."}
                </p>
              </div>
            ) : error ? (
              <div className="text-center py-10 text-sm text-destructive">
                {error}
              </div>
            ) : data ? (
              <>
                <DebtSection
                  title={t("debts.iOwe") || "I owe"}
                  emptyText={t("debts.iOweEmpty") || "No outstanding debts."}
                  pairs={data.owed}
                  direction="owe"
                  onSettle={handleSettle}
                  onSettleAll={
                    data.owed.length > 1 ? handleSettleAll : undefined
                  }
                />
                <DebtSection
                  title={t("debts.owedToMe") || "Owed to me"}
                  emptyText={
                    t("debts.owedToMeEmpty") || "No one owes this member."
                  }
                  pairs={data.owed_by}
                  direction="owed"
                  onSettle={undefined}
                  onSettleAll={undefined}
                />
              </>
            ) : null}
          </div>
        </SheetContent>
      </Sheet>

      {settlePair && (
        <SettlementQrModal
          tenantId={tenantId}
          toMemberId={settlePair.to_member_id}
          toMemberName={settlePair.to_member_name}
          totalAmount={settlePair.total_amount}
          transferCount={settlePair.transfer_count}
          isCreditor={false}
          fromMemberId={memberId ?? undefined}
          onSuccess={handleSettleSuccess}
          onClose={() => {
            setSettleOpen(false);
            setSettlePair(null);
          }}
        />
      )}
    </>
  );
}

function SummaryTile({
  label,
  amount,
  tone,
  icon,
}: {
  label: string;
  amount: number;
  tone: "destructive" | "emerald";
  icon: React.ReactNode;
}) {
  const toneClass =
    tone === "destructive"
      ? "text-destructive"
      : "text-emerald-600 dark:text-emerald-400";
  return (
    <div className="rounded-lg border border-border bg-card p-3 space-y-1">
      <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
        {icon}
        <span>{label}</span>
      </div>
      <p className={`text-lg font-semibold tabular-nums ${toneClass}`}>
        {formatVnd(Math.abs(amount))}
      </p>
    </div>
  );
}

function DebtSection({
  title,
  emptyText,
  pairs,
  direction,
  onSettle,
  onSettleAll,
}: {
  title: string;
  emptyText: string;
  pairs: DebtPair[];
  direction: "owe" | "owed";
  onSettle: ((pair: DebtPair) => void) | undefined;
  onSettleAll: (() => void) | undefined;
}) {
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-medium text-foreground">{title}</h2>
          <Badge variant="secondary" className="rounded-md text-xs">
            {pairs.length}
          </Badge>
        </div>
        {onSettleAll && (
          <Button
            variant="default"
            size="sm"
            className="h-8 rounded-md"
            onClick={onSettleAll}
          >
            <QrCode className="mr-1.5 h-3.5 w-3.5" />
            Settle all
          </Button>
        )}
      </div>
      {pairs.length === 0 ? (
        <Card className="rounded-lg border-border bg-card/50">
          <CardContent className="py-6 text-center text-sm text-muted-foreground">
            {emptyText}
          </CardContent>
        </Card>
      ) : (
        <Card className="rounded-lg border-border overflow-hidden bg-card">
          <CardContent className="p-0 divide-y divide-border/40">
            {pairs.map((pair) => (
              <PairRow
                key={pair.to_member_id}
                pair={pair}
                direction={direction}
                onSettle={onSettle}
              />
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}

function PairRow({
  pair,
  direction,
  onSettle,
}: {
  pair: DebtPair;
  direction: "owe" | "owed";
  onSettle: ((pair: DebtPair) => void) | undefined;
}) {
  const [expanded, setExpanded] = useState(false);
  const toneClass =
    direction === "owe"
      ? "text-destructive"
      : "text-emerald-600 dark:text-emerald-400";
  const amountPrefix = direction === "owe" ? "-" : "+";
  const hasTransfers = pair.transfers && pair.transfers.length > 0;

  return (
    <div className="transition-colors">
      <div
        className="flex items-center justify-between gap-3 p-4 hover:bg-muted/30 cursor-pointer"
        onClick={() => hasTransfers && setExpanded((v) => !v)}
        role={hasTransfers ? "button" : undefined}
        aria-expanded={hasTransfers ? expanded : undefined}
      >
        <div className="min-w-0 flex-1 flex items-center gap-2">
          {hasTransfers ? (
            expanded ? (
              <ChevronDown className="h-4 w-4 text-muted-foreground shrink-0" />
            ) : (
              <ChevronRight className="h-4 w-4 text-muted-foreground shrink-0" />
            )
          ) : (
            <span className="w-4" />
          )}
          <div className="min-w-0">
            <p className="font-medium truncate">{pair.to_member_name}</p>
            <p className="text-xs text-muted-foreground">
              {pair.transfer_count}{" "}
              {pair.transfer_count === 1 ? "transfer" : "transfers"}
              {pair.paid_amount > 0 && (
                <>
                  {" · "}
                  <span className="text-emerald-600 dark:text-emerald-400">
                    {formatVnd(pair.paid_amount)} paid
                  </span>
                </>
              )}
            </p>
          </div>
        </div>
        <div className="text-right flex items-center gap-3 shrink-0">
          <div className="text-right">
            <p className={`font-semibold tabular-nums ${toneClass}`}>
              {amountPrefix}
              {formatVnd(pair.remaining_amount)}
            </p>
            <p className="text-xs text-muted-foreground">
              of {formatVnd(pair.total_amount)}
            </p>
          </div>
          {onSettle && pair.remaining_amount > 0 && (
            <Button
              variant="outline"
              size="sm"
              className="h-8 rounded-md"
              onClick={(e) => {
                e.stopPropagation();
                onSettle(pair);
              }}
            >
              <QrCode className="mr-1.5 h-3.5 w-3.5" />
              Settle
            </Button>
          )}
        </div>
      </div>

      {expanded && hasTransfers && (
        <div className="border-t border-border/40 bg-muted/20 px-4 py-2">
          <ul className="divide-y divide-border/40">
            {pair.transfers!.map((t) => (
              <TransferLine key={t.id} transfer={t} direction={direction} />
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function TransferLine({
  transfer,
  direction,
}: {
  transfer: TransferInPair;
  direction: "owe" | "owed";
}) {
  const toneClass =
    direction === "owe"
      ? "text-destructive"
      : "text-emerald-600 dark:text-emerald-400";
  const amountPrefix = direction === "owe" ? "-" : "+";
  const dateLabel = new Date(transfer.created_at).toLocaleDateString();
  const statusBadge = <StatusBadge status={transfer.status} />;

  return (
    <li className="py-2.5 flex items-start gap-3 text-sm">
      <div className="text-muted-foreground pt-0.5">{statusBadge}</div>
      <div className="min-w-0 flex-1">
        <p className="truncate">
          {transfer.description || (
            <span className="text-muted-foreground italic">
              (no description)
            </span>
          )}
        </p>
        <p className="text-xs text-muted-foreground flex items-center gap-1 mt-0.5">
          <Calendar className="h-3 w-3" />
          {dateLabel}
        </p>
      </div>
      <div className="text-right shrink-0">
        <p className={`tabular-nums font-medium ${toneClass}`}>
          {amountPrefix}
          {formatVnd(transfer.remaining_amount)}
        </p>
        <p className="text-xs text-muted-foreground">
          of {formatVnd(transfer.amount)}
        </p>
      </div>
    </li>
  );
}

function StatusBadge({ status }: { status: string }) {
  if (status === "pending") {
    return (
      <Badge
        variant="secondary"
        className="bg-amber-500/10 text-amber-700 dark:text-amber-400 rounded-md"
        title="Pending"
      >
        <CircleDashed className="h-3 w-3" />
      </Badge>
    );
  }
  if (status === "progressing") {
    return (
      <Badge
        variant="secondary"
        className="bg-sky-500/10 text-sky-700 dark:text-sky-400 rounded-md"
        title="In review"
      >
        <Loader2 className="h-3 w-3" />
      </Badge>
    );
  }
  if (status === "partially_paid") {
    return (
      <Badge
        variant="secondary"
        className="bg-violet-500/10 text-violet-700 dark:text-violet-400 rounded-md"
        title="Partially paid"
      >
        <CheckCircle2 className="h-3 w-3" />
      </Badge>
    );
  }
  return (
    <Badge variant="secondary" className="rounded-md" title={status}>
      {status}
    </Badge>
  );
}

export default DebtListPanel;
