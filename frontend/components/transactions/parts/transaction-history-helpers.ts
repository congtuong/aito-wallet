import { statusVariant } from "@/components/finance/helpers/finance-status";
import type { MemberResponse } from "@/components/members/types/member";
import type { PaymentResponse } from "@/components/transactions/types/payment";
import type { TransferResponse } from "@/components/transactions/types/transfer";

export type TypeFilter = "all" | "payments" | "transfers";
export type StatusFilter = "all" | "pending" | "completed" | "verified" | "rejected";

export interface UnifiedTransaction {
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

export const getMemberName = (
  members: MemberResponse[],
  memberId: string | null,
  fallbackUnknown = "Unknown",
): string => {
  if (!memberId) return fallbackUnknown;
  return members.find((member) => member.id === memberId)?.name ?? memberId;
};

/**
 * The badge variant for a raw status. The mapping belongs to the shared
 * finance status helper, so a table cell and a badge never disagree.
 */
export const getStatusVariant = (
  status: string,
): "secondary" | "destructive" | "outline" =>
  statusVariant(status, "transfer") as "secondary" | "destructive" | "outline";

export const mergeTransactions = (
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

export const filterTransactions = (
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
