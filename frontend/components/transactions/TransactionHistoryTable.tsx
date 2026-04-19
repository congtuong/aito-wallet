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
  memberId: string | null
): string => {
  if (!memberId) return "Unknown";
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
      toast.error("Your account is not linked to a tenant member");
      return;
    }

    setIsUpdating(paymentId);
    try {
      await paymentApi.verify(tenantId, paymentId, currentTenantMember.id);
      toast.success("Payment verified");
      onRefresh();
    } catch (error) {
      toast.error("Failed to verify payment");
      console.error(error);
    } finally {
      setIsUpdating(null);
    }
  };

  const handleRejectPayment = async (paymentId: string) => {
    if (!currentTenantMember) {
      toast.error("Your account is not linked to a tenant member");
      return;
    }

    setIsUpdating(paymentId);
    try {
      await paymentApi.reject(tenantId, paymentId, currentTenantMember.id);
      toast.success("Payment rejected");
      onRefresh();
    } catch (error) {
      toast.error("Failed to reject payment");
      console.error(error);
    } finally {
      setIsUpdating(null);
    }
  };

  const handleDeleteTransfer = async (transferId: string) => {
    if (!confirm("Are you sure you want to delete this transfer?")) {
      return;
    }

    try {
      await transferApi.delete(tenantId, transferId);
      toast.success("Transfer deleted");
      onRefresh();
    } catch (error) {
      toast.error("Failed to delete transfer");
      console.error(error);
    }
  };

  const handleApproveTransfer = async (transferId: string) => {
    if (!currentTenantMember) {
      toast.error("Your account is not linked to a tenant member");
      return;
    }

    setIsUpdating(transferId);
    try {
      await paymentApi.approvePayment(tenantId, transferId);
      toast.success("Payment approved");
      onRefresh();
    } catch (error) {
      toast.error("Failed to approve payment");
      console.error(error);
    } finally {
      setIsUpdating(null);
    }
  };

  const handleRejectTransfer = async (transferId: string) => {
    if (!currentTenantMember) {
      toast.error("Your account is not linked to a tenant member");
      return;
    }

    setIsUpdating(transferId);
    try {
      await paymentApi.rejectPayment(tenantId, transferId);
      toast.success("Payment rejected");
      onRefresh();
    } catch (error) {
      toast.error("Failed to reject payment");
      console.error(error);
    } finally {
      setIsUpdating(null);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Transaction History</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-4 md:grid-cols-3">
          <div className="space-y-2">
            <Label>Type</Label>
            <Select
              value={typeFilter}
              onValueChange={(value) => setTypeFilter(value as TypeFilter)}
            >
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All types</SelectItem>
                <SelectItem value="payments">Payments</SelectItem>
                <SelectItem value="transfers">Transfers</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2">
            <Label>Status</Label>
            <Select
              value={statusFilter}
              onValueChange={(value) =>
                setStatusFilter(value as StatusFilter)
              }
            >
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All statuses</SelectItem>
                <SelectItem value="pending">Pending</SelectItem>
                <SelectItem value="completed">Completed</SelectItem>
                <SelectItem value="verified">Verified</SelectItem>
                <SelectItem value="rejected">Rejected</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2">
            <Label>Member</Label>
            <Select value={memberFilter} onValueChange={setMemberFilter}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All members</SelectItem>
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
          <div className="flex h-48 items-center justify-center">
            <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
          </div>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Type</TableHead>
                <TableHead>From</TableHead>
                <TableHead>To</TableHead>
                <TableHead>Amount</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Source/Method</TableHead>
                <TableHead>Date</TableHead>
                <TableHead className="text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {filteredTransactions.length === 0 ? (
                <TableRow>
                  <TableCell
                    colSpan={8}
                    className="h-24 text-center text-muted-foreground"
                  >
                    No transactions found
                  </TableCell>
                </TableRow>
              ) : (
                filteredTransactions.map((transaction) => (
                  <TableRow key={transaction.id}>
                    <TableCell className="capitalize">
                      <Badge variant="outline">{transaction.type}</Badge>
                    </TableCell>
                    <TableCell>
                      {transaction.type === "payment" ? "-" : getMemberName(members, transaction.from)}
                    </TableCell>
                    <TableCell>{getMemberName(members, transaction.to)}</TableCell>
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
                      {new Date(transaction.created_at).toLocaleString()}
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
                            No actions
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
