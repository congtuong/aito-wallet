"use client";

import { use, useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import gsap from "gsap";
import { useAuth } from "@/lib/auth";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import { formatVnd, memberApi, paymentApi } from "@/lib/api";
import type { MemberResponse, PaymentResponse } from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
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
import { Loader2, Check, X } from "lucide-react";

type PaymentStatusFilter = "all" | "pending" | "verified" | "rejected";
type PaymentSourceFilter = "all" | "manual" | "sepay";

export default function PaymentsPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const { tenantId } = use(params);
  const { user } = useAuth();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isUpdating, setIsUpdating] = useState<string | null>(null);
  const [payments, setPayments] = useState<PaymentResponse[]>([]);
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [statusFilter, setStatusFilter] = useState<PaymentStatusFilter>("all");
  const [sourceFilter, setSourceFilter] = useState<PaymentSourceFilter>("all");
  const [memberFilter, setMemberFilter] = useState<string>("all");
  const [memberId, setMemberId] = useState("");
  const [amount, setAmount] = useState("");
  const [description, setDescription] = useState("");

  const currentTenantMember = findCurrentTenantMember(members, user?.id);

  const loadPage = useCallback(() => {
    setIsLoading(true);

    Promise.all([
      memberApi.list(tenantId),
      paymentApi.list(tenantId, {
        ...(statusFilter !== "all" ? { status: statusFilter } : {}),
        ...(sourceFilter !== "all" ? { source: sourceFilter } : {}),
        ...(memberFilter !== "all" ? { member_id: memberFilter } : {}),
      }),
    ])
      .then(([membersData, paymentsData]) => {
        setMembers(membersData);
        setPayments(paymentsData);
      })
      .catch(() => toast.error("Failed to load payments"))
      .finally(() => setIsLoading(false));
  }, [memberFilter, sourceFilter, statusFilter, tenantId]);

  useEffect(() => {
    loadPage();
  }, [loadPage]);

  useEffect(() => {
    if (!containerRef.current) return;
    gsap.fromTo(
      containerRef.current.querySelectorAll("[data-payments-card]"),
      { opacity: 0, y: 16 },
      { opacity: 1, y: 0, duration: 0.35, stagger: 0.08, ease: "power2.out" },
    );
  }, [isLoading]);

  const getMemberName = (currentMemberId: string) => {
    return (
      members.find((member) => member.id === currentMemberId)?.name ??
      currentMemberId
    );
  };

  const handleCreate = async (event: React.FormEvent) => {
    event.preventDefault();

    const amountValue = Number(amount);
    if (!memberId || amountValue <= 0) {
      toast.error("Please select a member and enter a valid amount");
      return;
    }

    setIsSubmitting(true);
    try {
      await paymentApi.create(tenantId, {
        member_id: memberId,
        amount: amountValue,
        description: description || undefined,
      });
      setAmount("");
      setDescription("");
      setMemberId("");
      loadPage();
      toast.success("Payment recorded successfully");
    } catch (error) {
      console.error(error);
      toast.error("Failed to record payment");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleStatusUpdate = async (
    paymentId: string,
    action: "verify" | "reject",
  ) => {
    if (!currentTenantMember) {
      toast.error("Your account is not linked to a tenant member");
      return;
    }

    setIsUpdating(paymentId);
    try {
      const updated =
        action === "verify"
          ? await paymentApi.verify(tenantId, paymentId, currentTenantMember.id)
          : await paymentApi.reject(
              tenantId,
              paymentId,
              currentTenantMember.id,
            );

      setPayments((currentPayments) => {
        const nextPayments = currentPayments.map((payment) =>
          payment.id === paymentId ? updated : payment,
        );
        if (statusFilter !== "all") {
          return nextPayments.filter(
            (payment) => payment.status === statusFilter,
          );
        }
        return nextPayments;
      });
      toast.success(
        action === "verify"
          ? "Payment verified successfully"
          : "Payment rejected successfully",
      );
    } catch (error) {
      console.error(error);
      toast.error(`Failed to ${action} payment`);
    } finally {
      setIsUpdating(null);
    }
  };

  const getStatusVariant = (status: string) => {
    switch (status) {
      case "verified":
        return "secondary";
      case "rejected":
        return "destructive";
      default:
        return "outline";
    }
  };

  return (
    <div ref={containerRef} className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Payments</h1>
        <p className="text-muted-foreground">
          Record, review, and verify member payments
        </p>
      </div>

      <Card data-payments-card>
        <CardHeader>
          <CardTitle>Record Manual Payment</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleCreate} className="space-y-4">
            <div className="grid gap-4 md:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="member">Member *</Label>
                <Select value={memberId} onValueChange={setMemberId}>
                  <SelectTrigger id="member">
                    <SelectValue placeholder="Select member" />
                  </SelectTrigger>
                  <SelectContent>
                    {members.map((member) => (
                      <SelectItem key={member.id} value={member.id}>
                        {member.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-2">
                <Label htmlFor="amount">Amount (VND) *</Label>
                <Input
                  id="amount"
                  type="number"
                  min="0"
                  step="1000"
                  value={amount}
                  onChange={(event) => setAmount(event.target.value)}
                />
              </div>
            </div>

            <div className="space-y-2">
              <Label htmlFor="description">Description</Label>
              <Input
                id="description"
                value={description}
                onChange={(event) => setDescription(event.target.value)}
              />
            </div>

            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting && (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              )}
              Record Payment
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card data-payments-card>
        <CardHeader>
          <CardTitle>Payment History</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-4 md:grid-cols-3">
            <div className="space-y-2">
              <Label>Status</Label>
              <Select
                value={statusFilter}
                onValueChange={(value) =>
                  setStatusFilter(value as PaymentStatusFilter)
                }
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All statuses</SelectItem>
                  <SelectItem value="pending">Pending</SelectItem>
                  <SelectItem value="verified">Verified</SelectItem>
                  <SelectItem value="rejected">Rejected</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-2">
              <Label>Source</Label>
              <Select
                value={sourceFilter}
                onValueChange={(value) =>
                  setSourceFilter(value as PaymentSourceFilter)
                }
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All sources</SelectItem>
                  <SelectItem value="manual">Manual</SelectItem>
                  <SelectItem value="sepay">SePay</SelectItem>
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
                  <TableHead>Member</TableHead>
                  <TableHead>Amount</TableHead>
                  <TableHead>Source</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Date</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {payments.length === 0 ? (
                  <TableRow>
                    <TableCell
                      colSpan={6}
                      className="h-24 text-center text-muted-foreground"
                    >
                      No payments found
                    </TableCell>
                  </TableRow>
                ) : (
                  payments.map((payment) => (
                    <TableRow key={payment.id}>
                      <TableCell>{getMemberName(payment.member_id)}</TableCell>
                      <TableCell>{formatVnd(payment.amount)}</TableCell>
                      <TableCell className="capitalize">
                        {payment.source}
                      </TableCell>
                      <TableCell>
                        <Badge variant={getStatusVariant(payment.status)}>
                          {payment.status}
                        </Badge>
                      </TableCell>
                      <TableCell>
                        {new Date(payment.created_at).toLocaleString()}
                      </TableCell>
                      <TableCell className="text-right">
                        {payment.status === "pending" ? (
                          <div className="flex justify-end gap-2">
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() =>
                                handleStatusUpdate(payment.id, "verify")
                              }
                              disabled={isUpdating === payment.id}
                            >
                              {isUpdating === payment.id ? (
                                <Loader2 className="h-4 w-4 animate-spin" />
                              ) : (
                                <Check className="h-4 w-4" />
                              )}
                            </Button>
                            <Button
                              variant="destructive"
                              size="sm"
                              onClick={() =>
                                handleStatusUpdate(payment.id, "reject")
                              }
                              disabled={isUpdating === payment.id}
                            >
                              {isUpdating === payment.id ? (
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
    </div>
  );
}
