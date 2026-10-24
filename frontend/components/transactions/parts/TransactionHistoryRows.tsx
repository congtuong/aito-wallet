"use client";

import { Check, X, Trash2, Loader2 } from "lucide-react";
import { formatVnd } from "@/lib/api";
import { Badge } from "@/components/members/ui/badge";
import { Button } from "@/components/members/ui/button";
import {
  TableCell,
  TableRow,
} from "@/components/members/ui/table";
import type { MemberResponse } from "@/components/members/types/member";
import {
  getMemberName,
  getStatusVariant,
  type UnifiedTransaction,
} from "./transaction-history-helpers";
import type { Translate } from "./translate";

export interface TransactionRowActionsProps {
  transaction: UnifiedTransaction;
  currentTenantMember: MemberResponse | null;
  isUpdating: boolean;
  onVerifyPayment: (paymentId: string) => void;
  onRejectPayment: (paymentId: string) => void;
  onApproveTransfer: (transferId: string) => void;
  onRejectTransfer: (transferId: string) => void;
  onDeleteTransfer: (transferId: string) => void;
  t: Translate;
}

export function TransactionRowActions({
  transaction,
  currentTenantMember,
  isUpdating,
  onVerifyPayment,
  onRejectPayment,
  onApproveTransfer,
  onRejectTransfer,
  onDeleteTransfer,
  t,
}: TransactionRowActionsProps) {
  if (transaction.type === "payment") {
    if (transaction.status === "pending" && currentTenantMember) {
      return (
        <div className="flex justify-end gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => onVerifyPayment(transaction.id)}
            disabled={isUpdating}
            title={t("common.verify")}
            aria-label={t("common.verify")}
          >
            {isUpdating ? (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <Check className="h-4 w-4" aria-hidden="true" />
            )}
          </Button>
          <Button
            variant="destructive"
            size="sm"
            onClick={() => onRejectPayment(transaction.id)}
            disabled={isUpdating}
            title={t("common.reject")}
            aria-label={t("common.reject")}
          >
            {isUpdating ? (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <X className="h-4 w-4" aria-hidden="true" />
            )}
          </Button>
        </div>
      );
    }

    return (
      <span className="text-sm text-muted-foreground">
        {t("transactions.noActions")}
      </span>
    );
  }

  return (
    <div className="flex justify-end gap-2">
      {transaction.status === "progressing" &&
        currentTenantMember?.id === transaction.to && (
          <>
            <Button
              variant="outline"
              size="sm"
              onClick={() => onApproveTransfer(transaction.id)}
              disabled={isUpdating}
              title={t("common.approve")}
              aria-label={t("common.approve")}
            >
              {isUpdating ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <Check className="h-4 w-4" aria-hidden="true" />
              )}
            </Button>
            <Button
              variant="destructive"
              size="sm"
              onClick={() => onRejectTransfer(transaction.id)}
              disabled={isUpdating}
              title={t("common.reject")}
            >
              {isUpdating ? (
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
        onClick={() => onDeleteTransfer(transaction.id)}
        title={t("common.delete")}
        aria-label={t("common.delete")}
      >
        <Trash2 className="h-4 w-4 text-destructive" aria-hidden="true" />
      </Button>
    </div>
  );
}

export interface TransactionHistoryRowsProps {
  transactions: UnifiedTransaction[];
  members: MemberResponse[];
  currentTenantMember: MemberResponse | null;
  isUpdatingId: string | null;
  onVerifyPayment: (paymentId: string) => void;
  onRejectPayment: (paymentId: string) => void;
  onApproveTransfer: (transferId: string) => void;
  onRejectTransfer: (transferId: string) => void;
  onDeleteTransfer: (transferId: string) => void;
  intlLocale: string;
  t: Translate;
}

export function TransactionHistoryRows({
  transactions,
  members,
  currentTenantMember,
  isUpdatingId,
  onVerifyPayment,
  onRejectPayment,
  onApproveTransfer,
  onRejectTransfer,
  onDeleteTransfer,
  intlLocale,
  t,
}: TransactionHistoryRowsProps) {
  if (transactions.length === 0) {
    return (
      <TableRow>
        <TableCell
          colSpan={8}
          className="h-24 text-center text-muted-foreground"
        >
          {t("transactions.empty")}
        </TableCell>
      </TableRow>
    );
  }

  return (
    <>
      {transactions.map((transaction) => (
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
            <TransactionRowActions
              transaction={transaction}
              currentTenantMember={currentTenantMember}
              isUpdating={isUpdatingId === transaction.id}
              onVerifyPayment={onVerifyPayment}
              onRejectPayment={onRejectPayment}
              onApproveTransfer={onApproveTransfer}
              onRejectTransfer={onRejectTransfer}
              onDeleteTransfer={onDeleteTransfer}
              t={t}
            />
          </TableCell>
        </TableRow>
      ))}
    </>
  );
}
