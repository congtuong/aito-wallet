"use client";

import { useState } from "react";
import { toast } from "sonner";
import { formatVnd, paymentApi, transferApi } from "@/lib/api";
import type {
  MemberResponse,
  PaymentResponse,
  TransferResponse,
} from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Check, X, Trash2, Loader2 } from "lucide-react";
import { useLocale } from "@/lib/locale-context";
import { toIntlLocale } from "@/lib/i18n";

type TypeFilter = "all" | "payments" | "transfers";
type StatusFilter = "all" | "pending" | "completed" | "verified" | "rejected";

interface UnifiedTransaction {
  id: string;
  type: "payment" | "transfer";
  created_at: string;
  from: string | null;
  to: string;
  amount: number;
  status: string;
  source: string | null;
  method: string | null;
  settlementDate: string | null;
  description: string | null;
  cash_out_id?: string | null;
}

export interface TransactionHistoryTableProps {
  payments: PaymentResponse[];
  transfers: TransferResponse[];
  members: MemberResponse[];
  isLoading: boolean;
  tenantId: string;
  currentTenantMember: MemberResponse | null;
  onRefresh: () => void;
}

const getMemberName = (
  members: MemberResponse[],
  memberId: string | null,
  fallbackUnknown = "Unknown",
): string => {
  if (!memberId) return fallbackUnknown;
  return members.find((member) => member.id === memberId)?.name ?? memberId;
};

const getStatusVariant = (status: string): "secondary" | "destructive" | "outline" => {
  switch (status) {
    case "verified":
    case "completed":
      return "secondary";
    case "rejected":
      return "destructive";
    default:
      return "outline";
  }
};

const mergeTransactions = (
  payments: PaymentResponse[],
  transfers: TransferResponse[]
): UnifiedTransaction[] => {
  const paymentTransactions: UnifiedTransaction[] = payments.map((payment) => ({
    id: payment.id,
    type: "payment" as const,
    created_at: payment.created_at,
    from: null,
    to: payment.to_member_id,
    amount: payment.amount,
    status: payment.status,
    source: payment.source,
    method: null,
    settlementDate: null,
    description: payment.description ?? null,
  }));

  const transferTransactions: UnifiedTransaction[] = transfers
    .filter((t) => t.from_member_id !== null)
    .map((transfer) => ({
      id: transfer.id,
      type: "transfer" as const,
      created_at: transfer.created_at,
      from: transfer.from_member_id,
      to: transfer.to_member_id,
      amount: transfer.amount,
      status: transfer.status,
      source: null,
      method: null,
      settlementDate: transfer.completed_at ?? null,
      description: transfer.description ?? null,
      cash_out_id: transfer.cash_out_id ?? null,
    }));

  const merged = [...paymentTransactions, ...transferTransactions];
  return merged.sort(
    (a, b) =>
      new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
  );
};

const filterTransactions = (
  transactions: UnifiedTransaction[],
  typeFilter: TypeFilter,
  statusFilter: StatusFilter,
  memberFilter: string
): UnifiedTransaction[] => {
  return transactions.filter((transaction) => {
    if (
      typeFilter !== "all" &&
      ((typeFilter === "payments" && transaction.type !== "payment") ||
        (typeFilter === "transfers" && transaction.type !== "transfer"))
    ) {
      return false;
    }

    if (statusFilter !== "all" && transaction.status !== statusFilter) {
      return false;
    }

    if (memberFilter !== "all") {
      const matchesFrom =
        transaction.type === "transfer" && transaction.from === memberFilter;
      const matchesTo = transaction.to === memberFilter;
      if (!matchesFrom && !matchesTo) {
        return false;
      }
    }

    return true;
  });
};

export default function TransactionHistoryTable({
  payments,
  transfers,
  members,
  isLoading,
  tenantId,
  currentTenantMember,
  onRefresh,
}: TransactionHistoryTableProps) {
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const [typeFilter, setTypeFilter] = useState<TypeFilter>("all");
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [memberFilter, setMemberFilter] = useState<string>("all");
  const [isUpdating, setIsUpdating] = useState<string | null>(null);

  const allTransactions = mergeTransactions(payments, transfers);
  const filteredTransactions = filterTransactions(
    allTransactions,
    typeFilter,
    statusFilter,
    memberFilter
  );

  const handleVerifyPayment = async (paymentId: string) => {
    if (!currentTenantMember) {
      toast.error(t("transactions.toast.unlinked"));
      return;
    }

    setIsUpdating(paymentId);
    try {
      await paymentApi.verify(tenantId, paymentId, currentTenantMember.id);
      toast.success(t("transactions.toast.paymentVerified"));
      onRefresh();
    } catch (error) {
      toast.error(t("transactions.toast.verifyFailed"));
      console.error(error);
    } finally {
      setIsUpdating(null);
    }
  };

  const handleRejectPayment = async (paymentId: string) => {
    if (!currentTenantMember) {
      toast.error(t("transactions.toast.unlinked"));
      return;
    }

    setIsUpdating(paymentId);
    try {
      await paymentApi.reject(tenantId, paymentId, currentTenantMember.id);
      toast.success(t("transactions.toast.paymentRejected"));
      onRefresh();
    } catch (error) {
      toast.error(t("transactions.toast.rejectFailed"));
      console.error(error);
    } finally {
      setIsUpdating(null);
    }
  };

  const handleDeleteTransfer = async (transferId: string) => {
    const txn = allTransactions.find((t) => t.id === transferId);
    const hasCashOut = txn && txn.cash_out_id;
    const confirmMsg = hasCashOut
      ? t("transactions.confirmDeleteCashOutTransfer")
      : t("transactions.confirmDelete");

    if (!confirm(confirmMsg)) {
      return;
    }

    try {
      await transferApi.delete(tenantId, transferId);
      toast.success(t("transactions.toast.transferDeleted"));
      onRefresh();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : t("transactions.toast.deleteFailed"));
      console.error(error);
    }
  };

  const handleApproveTransfer = async (transferId: string) => {
    if (!currentTenantMember) {
      toast.error(t("transactions.toast.unlinked"));
      return;
    }

    setIsUpdating(transferId);
    try {
      await paymentApi.approvePayment(tenantId, transferId);
      toast.success(t("transactions.toast.paymentApproved"));
      onRefresh();
    } catch (error) {
      toast.error(t("transactions.toast.approveFailed"));
      console.error(error);
    } finally {
      setIsUpdating(null);
    }
  };

  const handleRejectTransfer = async (transferId: string) => {
    if (!currentTenantMember) {
      toast.error(t("transactions.toast.unlinked"));
      return;
    }

    setIsUpdating(transferId);
    try {
      await paymentApi.rejectPayment(tenantId, transferId);
      toast.success(t("transactions.toast.paymentRejected"));
      onRefresh();
    } catch (error) {
      toast.error(t("transactions.toast.rejectFailed"));
      console.error(error);
    } finally {
      setIsUpdating(null);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("transactions.title")}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-4 md:grid-cols-3">
          <div className="space-y-2">
            <Label htmlFor="type-filter">{t("transactions.filter.type")}</Label>
            <Select
              value={typeFilter}
              onValueChange={(value) => setTypeFilter(value as TypeFilter)}
            >
              <SelectTrigger id="type-filter">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">{t("transactions.filter.allTypes")}</SelectItem>
                <SelectItem value="payments">{t("transactions.filter.payments")}</SelectItem>
                <SelectItem value="transfers">{t("transactions.filter.transfers")}</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="status-filter">{t("transactions.filter.status")}</Label>
            <Select
              value={statusFilter}
              onValueChange={(value) =>
                setStatusFilter(value as StatusFilter)
              }
            >
              <SelectTrigger id="status-filter">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">{t("transactions.filter.allStatuses")}</SelectItem>
                <SelectItem value="pending">{t("transactions.filter.pending")}</SelectItem>
                <SelectItem value="completed">{t("transactions.filter.completed")}</SelectItem>
                <SelectItem value="verified">{t("transactions.filter.verified")}</SelectItem>
                <SelectItem value="rejected">{t("transactions.filter.rejected")}</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2">
            <Label htmlFor="member-filter">{t("transactions.filter.member")}</Label>
            <Select value={memberFilter} onValueChange={setMemberFilter}>
              <SelectTrigger id="member-filter">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">{t("transactions.filter.allMembers")}</SelectItem>
                {members.map((member) => (
                  <SelectItem key={member.id} value={member.id}>
                    {member.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>

        {isLoading ? (
          <div className="flex h-48 items-center justify-center" role="status">
            <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
          </div>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>{t("transactions.table.type")}</TableHead>
                <TableHead>{t("transactions.table.from")}</TableHead>
                <TableHead>{t("transactions.table.to")}</TableHead>
                <TableHead>{t("transactions.table.amount")}</TableHead>
                <TableHead>{t("transactions.table.status")}</TableHead>
                <TableHead>{t("transactions.table.source")}</TableHead>
                <TableHead>{t("transactions.table.date")}</TableHead>
                <TableHead className="text-right">{t("transactions.table.actions")}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {filteredTransactions.length === 0 ? (
                <TableRow>
                  <TableCell
                    colSpan={8}
                    className="h-24 text-center text-muted-foreground"
                  >
                    {t("transactions.empty")}
                  </TableCell>
                </TableRow>
              ) : (
                filteredTransactions.map((transaction) => (
                  <TableRow key={transaction.id}>
                    <TableCell className="capitalize">
                      <Badge variant="outline">{transaction.type}</Badge>
                    </TableCell>
                    <TableCell>
                      {transaction.type === "payment" ? "-" : getMemberName(members, transaction.from, t("transactions.unknown"))}
                    </TableCell>
                    <TableCell>{getMemberName(members, transaction.to, t("transactions.unknown"))}</TableCell>
                    <TableCell>{formatVnd(transaction.amount)}</TableCell>
                    <TableCell>
                      <Badge variant={getStatusVariant(transaction.status)}>
                        {transaction.status}
                      </Badge>
                    </TableCell>
                    <TableCell className="capitalize">
                      {transaction.type === "payment"
                        ? transaction.source
                        : "-"}
                    </TableCell>
                    <TableCell>
                      {new Date(transaction.created_at).toLocaleString(intlLocale)}
                    </TableCell>
                    <TableCell className="text-right">
                      {transaction.type === "payment" ? (
                        transaction.status === "pending" && currentTenantMember ? (
                          <div className="flex justify-end gap-2">
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => handleVerifyPayment(transaction.id)}
                              disabled={isUpdating === transaction.id}
                              title={t("common.verify")}
                            >
                              {isUpdating === transaction.id ? (
                                <Loader2 className="h-4 w-4 animate-spin" />
                              ) : (
                                <Check className="h-4 w-4" />
                              )}
                            </Button>
                            <Button
                              variant="destructive"
                              size="sm"
                              onClick={() => handleRejectPayment(transaction.id)}
                              disabled={isUpdating === transaction.id}
                              title={t("common.reject")}
                            >
                              {isUpdating === transaction.id ? (
                                <Loader2 className="h-4 w-4 animate-spin" />
                              ) : (
                                <X className="h-4 w-4" />
                              )}
                            </Button>
                          </div>
                        ) : (
                          <span className="text-sm text-muted-foreground">
                            {t("transactions.noActions")}
                          </span>
                        )
                      ) : (
                        <div className="flex justify-end gap-2">
                          {transaction.status === "progressing" &&
                            currentTenantMember?.id === transaction.to && (
                              <>
                                <Button
                                  variant="outline"
                                  size="sm"
                                  onClick={() =>
                                    handleApproveTransfer(transaction.id)
                                  }
                                  disabled={isUpdating === transaction.id}
                                  title={t("common.approve")}
                                >
                                  {isUpdating === transaction.id ? (
                                    <Loader2 className="h-4 w-4 animate-spin" />
                                  ) : (
                                    <Check className="h-4 w-4" />
                                  )}
                                </Button>
                                <Button
                                  variant="destructive"
                                  size="sm"
                                  onClick={() =>
                                    handleRejectTransfer(transaction.id)
                                  }
                                  disabled={isUpdating === transaction.id}
                                  title={t("common.reject")}
                                >
                                  {isUpdating === transaction.id ? (
                                    <Loader2 className="h-4 w-4 animate-spin" />
                                  ) : (
                                    <X className="h-4 w-4" />
                                  )}
                                </Button>
                              </>
                            )}
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() => handleDeleteTransfer(transaction.id)}
                            title={t("common.delete")}
                          >
                            <Trash2 className="h-4 w-4 text-destructive" />
                          </Button>
                        </div>
                      )}
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        )}
      </CardContent>
    </Card>
  );
}
