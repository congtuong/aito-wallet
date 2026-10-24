"use client";

import { useState } from "react";
import { toast } from "sonner";
import { paymentApi, transferApi } from "@/lib/api";
import type { MemberResponse } from "@/components/members/types/member";
import type { PaymentResponse } from "@/components/transactions/types/payment";
import type { TransferResponse } from "@/components/transactions/types/transfer";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import {
  Table,
  TableBody,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/members/ui/table";
import { Loader2 } from "lucide-react";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale } from "@/lib/i18n";
import { TransactionHistoryFilters } from "./parts/TransactionHistoryFilters";
import { TransactionHistoryRows } from "./parts/TransactionHistoryRows";
import {
  filterTransactions,
  mergeTransactions,
  type StatusFilter,
  type TypeFilter,
  type UnifiedTransaction,
} from "./parts/transaction-history-helpers";
import type { Translate } from "./parts/translate";

function getDeleteConfirmMessage(
  txn: UnifiedTransaction | undefined,
  t: Translate,
): string {
  return txn && txn.cash_out_id
    ? t("transactions.confirmDeleteCashOutTransfer")
    : t("transactions.confirmDelete");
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
    const confirmMsg = getDeleteConfirmMessage(txn, t);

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
        <TransactionHistoryFilters
          typeFilter={typeFilter}
          statusFilter={statusFilter}
          memberFilter={memberFilter}
          members={members}
          onTypeFilterChange={setTypeFilter}
          onStatusFilterChange={setStatusFilter}
          onMemberFilterChange={setMemberFilter}
          t={t}
        />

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
              <TransactionHistoryRows
                transactions={filteredTransactions}
                members={members}
                currentTenantMember={currentTenantMember}
                isUpdatingId={isUpdating}
                onVerifyPayment={handleVerifyPayment}
                onRejectPayment={handleRejectPayment}
                onApproveTransfer={handleApproveTransfer}
                onRejectTransfer={handleRejectTransfer}
                onDeleteTransfer={handleDeleteTransfer}
                intlLocale={intlLocale}
                t={t}
              />
            </TableBody>
          </Table>
        )}
      </CardContent>
    </Card>
  );
}
