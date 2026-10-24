"use client";
import { useMemo } from "react";
import { Card, CardContent } from "@/components/cash-out/ui/card";
import { Button } from "@/components/members/ui/button";
import { Badge } from "@/components/members/ui/badge";
import { PaginationControls } from "@/components/finance/ui/pagination-controls";
import { EmptyState } from "@/components/members/ui/empty-state";
import { formatVnd } from "@/lib/api";
import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import type { PaymentResponse } from "@/components/transactions/types/payment";
import type { TransferResponse } from "@/components/transactions/types/transfer";
import type { ActivityLogResponse } from "@/components/members/types/activity";
import type { MemberResponse } from "@/components/members/types/member";
import {
  ArrowUpRight,
  ArrowDownLeft,
  ArrowRightLeft,
  QrCode,
  Trash2,
  Loader2,
  ClipboardList,
  Receipt,
  Activity as ActivityIcon,
} from "lucide-react";
import {
  activityEntityLabel,
  statusLabel,
  statusTone,
} from "@/components/finance/helpers/finance-status";

// Shared state shape that each view consumes.
// Keeps FinancePage in charge of fetching while letting views render independently.
export interface FinanceTabState {
  tenantId: string;
  intlLocale: string;
  currentMember: { id: string; role?: string } | null;
  isProcessing: string | null;
  members: MemberResponse[];
  expenses: {
    items: CashOutResponse[];
    loading: boolean;
    page: number;
    pageSize: number;
    totalPages: number;
    setPage: (p: number) => void;
    setPageSize: (s: number) => void;
  };
  payments: {
    items: PaymentResponse[];
    loading: boolean;
    page: number;
    pageSize: number;
    totalPages: number;
    setPage: (p: number) => void;
    setPageSize: (s: number) => void;
  };
  transfers: {
    items: TransferResponse[];
    loading: boolean;
    page: number;
    pageSize: number;
    totalPages: number;
    setPage: (p: number) => void;
    setPageSize: (s: number) => void;
  };
  activities: {
    items: ActivityLogResponse[];
    loading: boolean;
    page: number;
    pageSize: number;
    totalPages: number;
    setPage: (p: number) => void;
    setPageSize: (s: number) => void;
  };
  t: (key: string, vars?: Record<string, string | number>) => string;
  handlers: {
    onOpenCashOut: (id: string) => void;
    onOpenQr: (transferId: string) => void;
    onApprove: (id: string) => void;
    onReject: (id: string) => void;
    onRequestReview: (id: string) => void;
    onDelete: (id: string) => void;
  };
  helpers: {
    getTransferStatusColor: (status: string) => string;
    getActionBadgeVariant: (action: string) => "default" | "secondary" | "destructive" | "outline";
    canApprove: (transfer: TransferResponse) => boolean;
  };
}

function getTransferStatusColor(status: string) {
  switch (status) {
    case "pending":
      return "bg-accent/10 text-accent border-accent/20";
    case "progressing":
      return "bg-primary/10 text-primary border-primary/20";
    case "completed":
      return "bg-accent/10 text-accent border-accent/20";
    case "rejected":
      return "bg-destructive/10 text-destructive border-destructive/20";
    default:
      return "bg-muted/50 text-muted-foreground border-border";
  }
}

// Compact summary row: count + total — gives the user a quick read of what
// they're looking at before scrolling into the rows.
function TabSummary({
  count,
  total,
  totalTone = "destructive",
  countLabel,
  totalLabel,
  icon,
}: {
  count: number;
  total: number;
  totalTone?: "destructive" | "emerald" | "primary";
  countLabel?: string;
  totalLabel?: string;
  icon?: React.ReactNode;
}) {
  const tones = {
    destructive: "text-destructive",
    emerald: "text-accent dark:text-accent",
    primary: "text-foreground",
  } as const;
  return (
    <div className="flex items-center gap-3 text-xs text-muted-foreground">
      {icon}
      <span>
        {countLabel ? `${countLabel}: ` : ""}
        <span className="text-foreground font-medium tabular-nums">{count}</span>
      </span>
      <span className="h-3 w-px bg-border" />
      <span>
        {totalLabel ? `${totalLabel}: ` : ""}
        <span className={`font-semibold tabular-nums ${tones[totalTone]}`}>
          {formatVnd(total)}
        </span>
      </span>
    </div>
  );
}

export function ExpensesView({ s }: { s: FinanceTabState }) {
  const { expenses, intlLocale, t, handlers } = s;
  const summary = useMemo(() => {
    const total = expenses.items.reduce(
      (acc, e) => acc + (e?.total_amount || 0),
      0,
    );
    const open = expenses.items.filter((e) => e?.status === "open").length;
    return { total, open, count: expenses.items.length };
  }, [expenses.items]);

  if (expenses.loading && expenses.items.length === 0) {
    return (
      <div className="flex items-center justify-center py-10">
        <Loader2 className="h-6 w-6 animate-spin text-primary" />
      </div>
    );
  }
  if (expenses.items.length === 0) {
    return (
      <EmptyState
        title={t("finance.expenses.empty.title")}
        body={t("finance.expenses.empty.body")}
        icon={<Receipt className="h-7 w-7" />}
      />
    );
  }
  return (
    <div className="space-y-3">
      <TabSummary
        count={summary.count}
        total={summary.total}
        totalTone="destructive"
        countLabel={t("finance.expenses.summary.count")}
        totalLabel={t("finance.expenses.summary.total")}
        icon={<Receipt className="h-3.5 w-3.5" />}
      />
      <div className="grid gap-3 max-h-[60vh] overflow-y-auto pr-1 custom-scrollbar animate-page-in">
        {expenses.items.map((expense) => {
          const tone = statusTone(expense?.status, "cashout");
          return (
            <button
              key={expense?.id}
              type="button"
              onClick={() => expense?.id && handlers.onOpenCashOut(expense.id)}
              className="text-left w-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background"
            >
              <Card className="hover:border-primary/40 hover:bg-muted/30 transition-colors rounded-xl border-border overflow-hidden cursor-pointer">
                <CardContent className="p-0">
                  <div className="flex items-center justify-between p-4 gap-4">
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="h-9 w-9 rounded-lg bg-destructive/10 flex items-center justify-center shrink-0">
                        <ArrowUpRight className="h-4 w-4 text-destructive" />
                      </div>
                      <div className="min-w-0">
                        <p className="font-medium truncate">{expense?.title}</p>
                        <p className="text-xs text-muted-foreground">
                          {expense?.created_at
                            ? new Date(expense.created_at).toLocaleDateString(
                                intlLocale,
                                { day: "numeric", month: "short" },
                              )
                            : "-"}
                        </p>
                      </div>
                    </div>
                    <div className="text-right shrink-0 space-y-0.5">
                      <p className="font-semibold text-destructive">
                        -{formatVnd(expense?.total_amount || 0)}
                      </p>
                      <Badge
                        variant="outline"
                        className={`text-[10px] px-1.5 py-0 h-4 rounded-sm ${tone}`}
                      >
                        {statusLabel(expense?.status, "cashout")}
                      </Badge>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </button>
          );
        })}
      </div>
      <PaginationControls
        currentPage={expenses.page}
        totalPages={expenses.totalPages}
        onPageChange={expenses.setPage}
        pageSize={expenses.pageSize}
        onPageSizeChange={expenses.setPageSize}
      />
    </div>
  );
}

export function PaymentsView({ s }: { s: FinanceTabState }) {
  const { payments, members, currentMember, isProcessing, t, handlers } = s;
  const summary = useMemo(() => {
    const total = payments.items.reduce(
      (acc, p) => acc + (p?.amount || 0),
      0,
    );
    return { total, count: payments.items.length };
  }, [payments.items]);

  if (payments.loading && payments.items.length === 0) {
    return (
      <div className="flex items-center justify-center py-10">
        <Loader2 className="h-6 w-6 animate-spin text-primary" />
      </div>
    );
  }
  if (payments.items.length === 0) {
    return (
      <EmptyState
        title={t("finance.payments.empty.title")}
        body={t("finance.payments.empty.body")}
        icon={<ArrowDownLeft className="h-7 w-7" />}
      />
    );
  }
  return (
    <div className="space-y-3">
      <TabSummary
        count={summary.count}
        total={summary.total}
        totalTone="emerald"
        countLabel={t("finance.payments.summary.count")}
        totalLabel={t("finance.payments.summary.total")}
        icon={<ArrowDownLeft className="h-3.5 w-3.5" />}
      />
      <div className="grid gap-3 max-h-[60vh] overflow-y-auto pr-1 custom-scrollbar animate-page-in">
        {payments.items.map((payment) => {
          const tone = statusTone(payment?.status, "payment");
          return (
            <Card key={payment?.id} className="hover:border-primary/40 transition-colors rounded-xl border-border overflow-hidden">
              <CardContent className="p-0">
                <div className="flex items-center justify-between p-4">
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="h-9 w-9 rounded-lg bg-accent/10 flex items-center justify-center shrink-0">
                      <ArrowDownLeft className="h-4 w-4 text-accent" />
                    </div>
                    <div className="min-w-0">
                      <p className="font-medium truncate">
                        {payment?.member_name ||
                          members.find((m) => m.id === payment?.to_member_id)?.name ||
                          t("finance.member")}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {payment?.created_at
                          ? new Date(payment.created_at).toLocaleDateString(
                              s.intlLocale,
                              { day: "numeric", month: "short" },
                            )
                          : "-"}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-3 shrink-0">
                    <div className="text-right shrink-0">
                      <p className="font-semibold text-accent">
                        +{formatVnd(payment?.amount || 0)}
                      </p>
                      <Badge
                        variant="outline"
                        className={`text-[10px] px-1.5 py-0 h-4 rounded-sm ${tone}`}
                      >
                        {statusLabel(payment?.status, "payment")}
                      </Badge>
                    </div>
                    {currentMember?.role &&
                      ["admin", "owner"].includes(currentMember.role) && (
                        <Button
                          variant="ghost"
                          size="icon"
                          onClick={() => handlers.onDelete(payment.id)}
                          disabled={isProcessing === payment.id}
                          className="h-8 w-8 rounded-md hover:text-destructive"
                          title={t("transactions.delete")}
                          aria-label={t("transactions.delete")}
                        >
                          {isProcessing === payment.id ? (
                            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                          ) : (
                            <Trash2 className="h-4 w-4" aria-hidden="true" />
                          )}
                        </Button>
                      )}
                  </div>
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>
      <PaginationControls
        currentPage={payments.page}
        totalPages={payments.totalPages}
        onPageChange={payments.setPage}
        pageSize={payments.pageSize}
        onPageSizeChange={payments.setPageSize}
      />
    </div>
  );
}

export function TransfersView({ s }: { s: FinanceTabState }) {
  const { transfers, members, currentMember, isProcessing, t, handlers, helpers } = s;
  const summary = useMemo(() => {
    const total = transfers.items.reduce(
      (acc, tr) => acc + (tr?.amount || 0),
      0,
    );
    return { total, count: transfers.items.length };
  }, [transfers.items]);

  if (transfers.loading && transfers.items.length === 0) {
    return (
      <div className="flex items-center justify-center py-10">
        <Loader2 className="h-6 w-6 animate-spin text-primary" />
      </div>
    );
  }
  if (transfers.items.length === 0) {
    return (
      <EmptyState
        title={t("finance.transfers.empty.title")}
        body={t("finance.transfers.empty.body")}
        icon={<ArrowRightLeft className="h-7 w-7" />}
      />
    );
  }
  return (
    <div className="space-y-3">
      <TabSummary
        count={summary.count}
        total={summary.total}
        totalTone="primary"
        countLabel={t("finance.transfers.summary.count")}
        totalLabel={t("finance.transfers.summary.total")}
        icon={<ArrowRightLeft className="h-3.5 w-3.5" />}
      />
      <div className="grid gap-3 max-h-[60vh] overflow-y-auto pr-1 custom-scrollbar animate-page-in">
        {transfers.items.map((transfer) => {
          const color = helpers.getTransferStatusColor(transfer?.status);
          const canApprove = helpers.canApprove(transfer);
          const tone = statusTone(transfer?.status, "transfer");
          return (
            <Card key={transfer?.id} className="hover:border-primary/40 transition-colors rounded-xl border-border overflow-hidden">
              <CardContent className="p-0">
                <div className="flex items-center justify-between p-4 gap-4">
                  <div className="flex items-center gap-3 min-w-0">
                    <div className={`h-9 w-9 rounded-lg flex items-center justify-center shrink-0 ${color.split(" ")[0]}`}>
                      <ArrowRightLeft className={`h-4 w-4 ${color.split(" ")[1]}`} />
                    </div>
                    <div className="min-w-0">
                      <p className="font-medium truncate">
                        {members.find((m) => m.id === transfer?.from_member_id)?.name ||
                          t("finance.someone")}{" "}
                        →{" "}
                        {members.find((m) => m.id === transfer?.to_member_id)?.name ||
                          t("finance.someone")}
                      </p>
                      <div className="flex items-center gap-2 mt-0.5">
                        <Badge variant="outline" className={`text-[10px] px-1.5 py-0 h-4 rounded-sm ${tone}`}>
                          {statusLabel(transfer?.status, "transfer")}
                        </Badge>
                        <p className="text-xs text-muted-foreground truncate max-w-[160px]">
                          {transfer?.description ||
                            t("finance.transfer.defaultDescription")}
                        </p>
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <p className={`font-semibold ${color.split(" ")[1]}`}>
                      {formatVnd(transfer?.amount || 0)}
                    </p>
                    <span className="text-xs text-muted-foreground">
                      {transfer?.created_at
                        ? new Date(transfer.created_at).toLocaleDateString(s.intlLocale)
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
                      onClick={() => handlers.onOpenQr(transfer.id)}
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
                        onClick={() => handlers.onRequestReview(transfer.id)}
                      >
                        {t("finance.actions.review")}
                      </Button>
                    )}
                  {canApprove && (
                    <>
                      <Button
                        size="sm"
                        className="rounded-md h-7 px-2 text-xs bg-accent text-accent-foreground"
                        disabled={isProcessing === transfer?.id}
                        onClick={() => handlers.onApprove(transfer.id)}
                      >
                        {t("finance.actions.approve")}
                      </Button>
                      <Button
                        size="sm"
                        variant="destructive"
                        className="rounded-md h-7 px-2 text-xs"
                        disabled={isProcessing === transfer?.id}
                        onClick={() => handlers.onReject(transfer.id)}
                      >
                        {t("finance.actions.reject")}
                      </Button>
                    </>
                  )}
                  {(currentMember?.role === "admin" || currentMember?.role === "owner") && (
                    <Button
                      size="sm"
                      variant="ghost"
                      className="h-7 w-7 p-0 hover:text-destructive"
                      disabled={isProcessing === transfer?.id}
                      onClick={() => handlers.onDelete(transfer.id)}
                      title={t("common.delete")}
                      aria-label={t("common.delete")}
                    >
                      {isProcessing === transfer?.id ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                      ) : (
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      )}
                    </Button>
                  )}
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>
      <PaginationControls
        currentPage={transfers.page}
        totalPages={transfers.totalPages}
        onPageChange={transfers.setPage}
        pageSize={transfers.pageSize}
        onPageSizeChange={transfers.setPageSize}
      />
    </div>
  );
}

export function HistoryView({ s }: { s: FinanceTabState }) {
  const { activities, intlLocale, t, helpers } = s;
  const summary = useMemo(() => {
    // eslint-disable-next-line react-hooks/purity
    const now = Date.now();
    const last24h = activities.items.filter((a) => {
      if (!a?.created_at) return false;
      return now - new Date(a.created_at).getTime() < 24 * 3600 * 1000;
    }).length;
    return { count: activities.items.length, last24h };
  }, [activities.items]);

  if (activities.loading && activities.items.length === 0) {
    return (
      <div className="flex items-center justify-center py-10">
        <Loader2 className="h-6 w-6 animate-spin text-primary" />
      </div>
    );
  }
  return (
    <div className="space-y-3">
      <TabSummary
        count={summary.count}
        total={summary.last24h}
        totalTone="primary"
        countLabel={t("finance.history.summary.count")}
        totalLabel={t("finance.history.summary.last24h")}
        icon={<ActivityIcon className="h-3.5 w-3.5" />}
      />
      <Card className="rounded-xl border border-border overflow-hidden bg-card">
        <CardContent className="p-0">
          <div className="max-h-[60vh] overflow-y-auto custom-scrollbar animate-page-in">
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-xs font-medium text-muted-foreground bg-muted sticky top-0 z-10">
                  <tr>
                    <th className="px-4 py-2">{t("finance.audit.action")}</th>
                    <th className="px-4 py-2">{t("finance.audit.entity")}</th>
                    <th className="px-4 py-2">{t("finance.audit.member")}</th>
                    <th className="px-4 py-2">{t("finance.audit.date")}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/40">
                  {(activities.items || []).map((activity) => (
                    <tr key={activity?.id} className="hover:bg-muted/40 transition-colors">
                      <td className="px-4 py-2">
                        <Badge
                          variant="outline"
                          className="rounded-md capitalize"
                        >
                          {statusLabel(activity?.action, "activity")}
                        </Badge>
                      </td>
                      <td className="px-4 py-2 font-medium capitalize">
                        {activityEntityLabel(activity?.entity_type)}
                      </td>
                      <td className="px-4 py-2 text-muted-foreground">
                        {activity?.member_name || activity?.member_id || t("finance.audit.system")}
                      </td>
                      <td className="px-4 py-2 text-muted-foreground">
                        {activity?.created_at
                          ? new Date(activity.created_at).toLocaleString(intlLocale)
                          : "-"}
                      </td>
                    </tr>
                  ))}
                  {(!activities.items || activities.items.length === 0) && (
                    <tr>
                      <td colSpan={4} className="px-4 py-12 text-center">
                        <div className="flex flex-col items-center gap-2 text-muted-foreground">
                          <ClipboardList className="h-7 w-7" />
                          <p className="text-sm">{t("finance.empty.audit")}</p>
                        </div>
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
          <PaginationControls
            currentPage={activities.page}
            totalPages={activities.totalPages}
            onPageChange={activities.setPage}
            pageSize={activities.pageSize}
            onPageSizeChange={activities.setPageSize}
          />
        </CardContent>
      </Card>
    </div>
  );
}

// Re-export the local color helper so callers don't need to redefine it.
export { getTransferStatusColor };
