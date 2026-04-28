"use client";

import { use, useState, useEffect, useRef, useMemo, Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import gsap from "gsap";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
  Plus,
  ArrowUpRight,
  ArrowDownLeft,
  History as HistoryIcon,
  Filter,
  Download,
  Search,
  Loader2,
  ChevronLeft,
  ChevronRight,
  QrCode,
  ArrowRightLeft,
  Landmark,
  ShieldCheck,
  AlertCircle,
} from "lucide-react";
import { Input } from "@/components/ui/input";
import {
  cashOutApi,
  paymentApi,
  transferApi,
  activityApi,
  memberApi,
  formatVnd,
} from "@/lib/api";
import type {
  CashOutResponse,
  PaymentResponse,
  TransferResponse,
  ActivityLogResponse,
  MemberResponse,
} from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { useQuickAction } from "@/lib/quick-action-context";
import { useAuth } from "@/lib/auth";
import { toast } from "sonner";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { BankTransferQrCard } from "@/components/transactions/BankTransferQrCard";
import { SimpleTransferQrModal } from "@/components/transactions/SimpleTransferQrModal";
import { PaginationControls } from "@/components/ui/pagination-controls";

export default function FinancePage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  return (
    <Suspense
      fallback={
        <div className="flex h-[calc(100vh-8rem)] items-center justify-center">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
        </div>
      }
    >
      <FinanceContent params={params} />
    </Suspense>
  );
}

function FinanceContent({ params }: { params: Promise<{ tenantId: string }> }) {
  const { tenantId } = use(params);
  const { user } = useAuth();
  const { open: openQuickAction } = useQuickAction();
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialTab = searchParams.get("tab") || "expenses";

  const [activeTab, setActiveTab] = useState(initialTab);
  const [isLoading, setIsLoading] = useState(true);

  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [expenses, setExpenses] = useState<CashOutResponse[]>([]);
  const [payments, setPayments] = useState<PaymentResponse[]>([]);
  const [transfers, setTransfers] = useState<TransferResponse[]>([]);
  const [activities, setActivities] = useState<ActivityLogResponse[]>([]);

  const [selectedTransferId, setSelectedTransferId] = useState<string | null>(
    null,
  );
  const [isQrModalOpen, setIsQrModalOpen] = useState(false);
  const [isProcessing, setIsProcessing] = useState<string | null>(null);

  // Pagination States
  const [expensesPage, setExpensesPage] = useState(1);
  const [expensesTotal, setExpensesTotal] = useState(1);
  const [expensesPageSize, setExpensesPageSize] = useState(5);
  const [paymentsPageSize, setPaymentsPageSize] = useState(5);
  const [transfersPageSize, setTransfersPageSize] = useState(5);
  const [activityPageSize, setActivityPageSize] = useState(5);
  const [paymentsPage, setPaymentsPage] = useState(1);
  const [paymentsTotal, setPaymentsTotal] = useState(1);
  const [transfersPage, setTransfersPage] = useState(1);
  const [transfersTotal, setTransfersTotal] = useState(1);
  const [activityPage, setActivityPage] = useState(1);
  const [activityTotal, setActivityTotal] = useState(1);

  const headerRef = useRef<HTMLDivElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);

  const currentMember = useMemo(
    () => findCurrentTenantMember(members, user?.id),
    [members, user?.id],
  );

  const loadData = async (silent = false) => {
    if (!silent) setIsLoading(true);
    try {
      const [memRes, expRes, payRes, transRes, actRes] = await Promise.all([
        memberApi.list(tenantId, 1, 100),
        cashOutApi.list(tenantId, {
          page: expensesPage,
          page_size: expensesPageSize,
        }),
        paymentApi.list(tenantId, {
          page: paymentsPage,
          page_size: paymentsPageSize,
        }),
        transferApi.list(tenantId, transfersPage, transfersPageSize),
        activityApi.list(tenantId, activityPage, activityPageSize),
      ]);
      setMembers(memRes.items);
      setExpenses(expRes.items);
      setExpensesTotal(expRes.pages);
      setPayments(payRes.items);
      setPaymentsTotal(payRes.pages);
      setTransfers(transRes.items);
      setTransfersTotal(transRes.pages);
      setActivities(actRes.items);
      setActivityTotal(actRes.pages);
    } catch (error) {
      console.error("Failed to load finance data", error);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    const tab = searchParams.get("tab");
    if (tab && tab !== activeTab) {
      setActiveTab(tab);
    }
  }, [searchParams, activeTab]);

  useEffect(() => {
    if (tenantId) {
      loadData();
    }
  }, [
    tenantId,
    expensesPage,
    paymentsPage,
    transfersPage,
    activityPage,
    expensesPageSize,
    paymentsPageSize,
    transfersPageSize,
    activityPageSize,
  ]);

  useEffect(() => {
    if (!isLoading && headerRef.current && contentRef.current) {
      const ctx = gsap.context(() => {
        gsap.fromTo(
          headerRef.current,
          { y: -20, opacity: 0 },
          { y: 0, opacity: 1, duration: 0.6, ease: "power3.out" },
        );
        gsap.fromTo(
          contentRef.current,
          { y: 20, opacity: 0 },
          { y: 0, opacity: 1, duration: 0.6, delay: 0.2, ease: "power3.out" },
        );
      });
      return () => ctx.revert();
    }
  }, [isLoading]);

  const onTabChange = (value: string) => {
    setActiveTab(value);
    const params = new URLSearchParams(searchParams);
    params.set("tab", value);
    router.replace(`?${params.toString()}`, { scroll: false });
  };

  const handleApprove = async (transferId: string) => {
    setIsProcessing(transferId);
    try {
      await paymentApi.approvePayment(tenantId, transferId);
      toast.success("Transfer approved");
      loadData(true);
    } catch (error) {
      toast.error("Failed to approve");
    } finally {
      setIsProcessing(null);
    }
  };

  const handleReject = async (transferId: string) => {
    setIsProcessing(transferId);
    try {
      await paymentApi.rejectPayment(tenantId, transferId);
      toast.success("Transfer rejected");
      loadData(true);
    } catch (error) {
      toast.error("Failed to reject");
    } finally {
      setIsProcessing(null);
    }
  };

  const handleRequestReview = async (transferId: string) => {
    setIsProcessing(transferId);
    try {
      await paymentApi.requestReview(tenantId, transferId);
      toast.success("Review request sent");
      loadData(true);
    } catch (error) {
      toast.error("Failed to send request");
    } finally {
      setIsProcessing(null);
    }
  };

  const getActionBadgeVariant = (action: string) => {
    if (!action) return "outline";
    switch (action.toLowerCase()) {
      case "create":
        return "default";
      case "update":
      case "modify":
        return "secondary";
      case "delete":
      case "remove":
        return "destructive";
      default:
        return "outline";
    }
  };

  const canApprove = (transfer: TransferResponse) => {
    if (!currentMember) return false;
    if (transfer.status !== "progressing") return false;
    return (
      transfer.to_member_id === currentMember.id ||
      currentMember.role === "owner" ||
      currentMember.role === "admin"
    );
  };

  const getTransferStatusColor = (status: string) => {
    switch (status) {
      case "pending":
        return "bg-amber-500/10 text-amber-600 border-amber-500/20";
      case "progressing":
        return "bg-blue-500/10 text-blue-600 border-blue-500/20";
      case "completed":
        return "bg-emerald-500/10 text-emerald-600 border-emerald-500/20";
      case "rejected":
        return "bg-destructive/10 text-destructive border-destructive/20";
      default:
        return "bg-slate-500/10 text-slate-500 border-slate-500/20";
    }
  };

  const pendingTransfers = useMemo(() => {
    return (transfers || []).filter(
      (t) => t && (t.status === "pending" || t.status === "progressing"),
    );
  }, [transfers]);

  const myDebts = useMemo(() => {
    if (!currentMember) return [];
    return pendingTransfers.filter(
      (t) => t?.from_member_id === currentMember.id && t?.status === "pending",
    );
  }, [pendingTransfers, currentMember]);

  const reviewRequests = useMemo(() => {
    if (!currentMember) return [];
    return pendingTransfers.filter(
      (t) =>
        t?.to_member_id === currentMember.id && t?.status === "progressing",
    );
  }, [pendingTransfers, currentMember]);

  if (isLoading) {
    return (
      <div className="flex h-[calc(100vh-8rem)] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  return (
    <div className="space-y-8 pb-20">
      {/* Premium Header */}
      <div
        ref={headerRef}
        className="flex flex-col md:flex-row justify-between items-start md:items-center gap-6 bg-white p-8 rounded-[2.5rem] border border-primary/5 shadow-sm"
      >
        <div className="space-y-1">
          <h1 className="text-4xl font-heading font-black tracking-tight text-foreground">
            Finance Hub
          </h1>
          <p className="text-muted-foreground font-medium">
            {"Manage your group\u0027s financial records and activity."}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Button
            onClick={() => openQuickAction()}
            className="h-14 px-6 rounded-2xl bg-primary text-primary-foreground font-bold shadow-lg shadow-primary/20 hover:scale-105 transition-transform"
          >
            <Plus className="mr-2 h-5 w-5" />
            New Entry
          </Button>
          <Button
            variant="outline"
            className="h-14 w-14 rounded-2xl border-primary/10 bg-white"
          >
            <Download className="h-5 w-5 text-muted-foreground" />
          </Button>
        </div>
      </div>

      {/* Settlement Quick Access */}
      {currentMember &&
        transfers?.some(
          (t) =>
            t?.from_member_id === currentMember.id && t?.status === "pending",
        ) && (
          <div className="bg-gradient-to-br from-indigo-600 via-primary to-indigo-800 p-8 rounded-[2.5rem] shadow-xl shadow-primary/20 text-white relative overflow-hidden group">
            <div className="absolute top-0 right-0 w-64 h-64 bg-white/10 rounded-full -mr-20 -mt-20 blur-3xl group-hover:bg-white/20 transition-all duration-500" />
            <div className="relative z-10 flex flex-col md:flex-row items-center justify-between gap-6">
              <div className="space-y-2 text-center md:text-left">
                <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/20 backdrop-blur-md text-[10px] font-black uppercase tracking-widest border border-white/10">
                  <QrCode className="h-3 w-3" />
                  Action Required
                </div>
                <h2 className="text-2xl md:text-3xl font-black tracking-tight">
                  Pending Settlements
                </h2>
                <p className="text-white/70 font-medium max-w-md">
                  You have pending transfers that need to be settled. Use the QR
                  system for instant verification.
                </p>
              </div>

              <Dialog open={isQrModalOpen} onOpenChange={setIsQrModalOpen}>
                <Button
                  className="h-16 px-10 rounded-2xl bg-white text-primary font-black text-lg hover:bg-slate-50 hover:scale-105 transition-all shadow-xl"
                  onClick={() => {
                    const firstDebt = transfers?.find(
                      (t) =>
                        t?.from_member_id === currentMember.id &&
                        t?.status === "pending",
                    );
                    if (firstDebt) setSelectedTransferId(firstDebt.id);
                    setIsQrModalOpen(true);
                  }}
                >
                  Settle Now
                </Button>
                <DialogContent className="max-w-md p-0 overflow-hidden border-none shadow-2xl bg-transparent">
                  {selectedTransferId && (
                    <SimpleTransferQrModal
                      tenantId={tenantId}
                      transferId={selectedTransferId}
                      amount={
                        transfers.find((t) => t.id === selectedTransferId)
                          ?.amount || 0
                      }
                      receiverName={
                        members.find(
                          (m) =>
                            m.id ===
                            transfers.find((t) => t.id === selectedTransferId)
                              ?.to_member_id,
                        )?.name || "Receiver"
                      }
                      onSuccess={() => loadData(true)}
                    />
                  )}
                </DialogContent>
              </Dialog>
            </div>
          </div>
        )}

      {/* Tabs Section */}
      <div ref={contentRef}>
        <Tabs value={activeTab} className="w-full" onValueChange={onTabChange}>
          <div className="flex flex-col md:flex-row justify-between items-center mb-6 gap-4">
            <TabsList className="bg-slate-100/50 p-1.5 rounded-2xl h-auto self-start">
              <TabsTrigger
                value="expenses"
                className="rounded-xl px-6 py-2.5 data-[state=active]:bg-white data-[state=active]:shadow-sm font-bold transition-all"
              >
                Expenses
              </TabsTrigger>
              <TabsTrigger
                value="payments"
                className="rounded-xl px-6 py-2.5 data-[state=active]:bg-white data-[state=active]:shadow-sm font-bold transition-all"
              >
                Payments
              </TabsTrigger>
              <TabsTrigger
                value="transfers"
                className="rounded-xl px-6 py-2.5 data-[state=active]:bg-white data-[state=active]:shadow-sm font-bold transition-all"
              >
                Transfers
              </TabsTrigger>
              <TabsTrigger
                value="history"
                className="rounded-xl px-6 py-2.5 data-[state=active]:bg-white data-[state=active]:shadow-sm font-bold transition-all"
              >
                Audit Log
              </TabsTrigger>
            </TabsList>

            <div className="relative w-full md:w-64">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
              <Input
                placeholder="Search records..."
                className="pl-10 h-12 rounded-xl border-primary/5 bg-white/50"
              />
            </div>
          </div>

          <TabsContent
            value="expenses"
            className="mt-0 focus-visible:outline-none"
          >
            <div className="grid gap-4 max-h-[60vh] overflow-y-auto pr-2 custom-scrollbar">
              {expenses.length === 0 ? (
                <Card className="border-dashed border-2 p-12 text-center rounded-[2rem]">
                  <p className="text-muted-foreground italic">
                    No expense records found.
                  </p>
                </Card>
              ) : (
                expenses.map((expense) => (
                  <Link
                    key={expense?.id}
                    href={`/t/${tenantId}/cash-outs/${expense?.id}`}
                  >
                    <Card className="group hover:border-primary/20 hover:shadow-md transition-all rounded-[1.5rem] border-primary/5 overflow-hidden cursor-pointer">
                      <CardContent className="p-0">
                        <div className="flex items-center justify-between p-6">
                          <div className="flex items-center gap-4">
                            <div className="h-12 w-12 rounded-xl bg-destructive/5 flex items-center justify-center">
                              <ArrowUpRight className="h-6 w-6 text-destructive" />
                            </div>
                            <div>
                              <p className="font-bold text-lg group-hover:text-primary transition-colors">
                                {expense?.title}
                              </p>
                              <p className="text-[10px] text-muted-foreground font-black uppercase tracking-widest">
                                {expense?.created_at
                                  ? new Date(
                                      expense.created_at,
                                    ).toLocaleDateString(undefined, {
                                      day: "numeric",
                                      month: "long",
                                      year: "numeric",
                                    })
                                  : "-"}
                              </p>
                            </div>
                          </div>
                          <div className="text-right">
                            <p className="text-xl font-black text-destructive">
                              -{formatVnd(expense?.total_amount || 0)}
                            </p>
                            <span className="text-[10px] font-black uppercase bg-slate-100 px-2 py-0.5 rounded-full text-muted-foreground">
                              {expense?.status}
                            </span>
                          </div>
                        </div>
                      </CardContent>
                    </Card>
                  </Link>
                ))
              )}
            </div>
            <PaginationControls
              currentPage={expensesPage}
              totalPages={expensesTotal}
              onPageChange={setExpensesPage}
              pageSize={expensesPageSize}
              onPageSizeChange={setExpensesPageSize}
            />
          </TabsContent>

          <TabsContent
            value="payments"
            className="mt-0 focus-visible:outline-none"
          >
            <div className="grid gap-4 max-h-[60vh] overflow-y-auto pr-2 custom-scrollbar">
              {payments.length === 0 ? (
                <Card className="border-dashed border-2 p-12 text-center rounded-[2rem]">
                  <p className="text-muted-foreground italic">
                    No payment records found.
                  </p>
                </Card>
              ) : (
                payments.map((payment) => (
                  <Card
                    key={payment?.id}
                    className="group hover:border-primary/20 transition-all rounded-[1.5rem] border-primary/5 overflow-hidden"
                  >
                    <CardContent className="p-0">
                      <div className="flex items-center justify-between p-6">
                        <div className="flex items-center gap-4">
                          <div className="h-12 w-12 rounded-xl bg-emerald-500/5 flex items-center justify-center">
                            <ArrowDownLeft className="h-6 w-6 text-emerald-500" />
                          </div>
                          <div>
                            <p className="font-bold text-lg group-hover:text-primary transition-colors">
                              {payment?.member_name ||
                                members.find(
                                  (m) => m.id === payment?.to_member_id,
                                )?.name ||
                                "Member"}
                            </p>
                            <p className="text-[10px] text-muted-foreground font-black uppercase tracking-widest">
                              {payment?.created_at
                                ? new Date(
                                    payment.created_at,
                                  ).toLocaleDateString(undefined, {
                                    day: "numeric",
                                    month: "long",
                                  })
                                : "-"}
                            </p>
                          </div>
                        </div>
                        <div className="text-right">
                          <p className="text-xl font-black text-emerald-600">
                            +{formatVnd(payment?.amount || 0)}
                          </p>
                          <span className="text-[10px] font-black uppercase bg-slate-100 px-2 py-0.5 rounded-full text-muted-foreground">
                            {payment?.status}
                          </span>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                ))
              )}
            </div>
            <PaginationControls
              currentPage={paymentsPage}
              totalPages={paymentsTotal}
              onPageChange={setPaymentsPage}
              pageSize={paymentsPageSize}
              onPageSizeChange={setPaymentsPageSize}
            />
          </TabsContent>

          <TabsContent
            value="transfers"
            className="mt-0 focus-visible:outline-none"
          >
            <div className="grid gap-4 max-h-[60vh] overflow-y-auto pr-2 custom-scrollbar">
              {transfers.length === 0 ? (
                <Card className="border-dashed border-2 p-12 text-center rounded-[2rem]">
                  <p className="text-muted-foreground italic">
                    No peer-to-peer transfers found.
                  </p>
                </Card>
              ) : (
                transfers.map((transfer) => (
                  <Card
                    key={transfer?.id}
                    className="group hover:border-primary/20 transition-all rounded-[1.5rem] border-primary/5 overflow-hidden"
                  >
                    <CardContent className="p-0">
                      <div className="flex items-center justify-between p-6">
                        <div className="flex items-center gap-4">
                          <div
                            className={`h-12 w-12 rounded-xl flex items-center justify-center ${getTransferStatusColor(transfer?.status).split(" ")[0]}`}
                          >
                            <ArrowRightLeft
                              className={`h-6 w-6 ${getTransferStatusColor(transfer?.status).split(" ")[1]}`}
                            />
                          </div>
                          <div>
                            <p className="font-bold text-lg group-hover:text-primary transition-colors">
                              {members.find(
                                (m) => m.id === transfer?.from_member_id,
                              )?.name || "Someone"}{" "}
                              →{" "}
                              {members.find(
                                (m) => m.id === transfer?.to_member_id,
                              )?.name || "Someone"}
                            </p>
                            <div className="flex items-center gap-2 mt-0.5">
                              <Badge
                                variant="outline"
                                className={`text-[9px] uppercase font-black px-1.5 py-0 ${getTransferStatusColor(transfer?.status)}`}
                              >
                                {transfer?.status}
                              </Badge>
                              <p className="text-[10px] text-muted-foreground font-black uppercase tracking-widest">
                                {transfer?.description ||
                                  "Peer-to-peer transfer"}
                              </p>
                            </div>
                          </div>
                        </div>
                        <div className="flex items-center gap-6">
                          <div className="text-right">
                            <p
                              className={`text-xl font-black ${getTransferStatusColor(transfer?.status).split(" ")[1]}`}
                            >
                              {formatVnd(transfer?.amount || 0)}
                            </p>
                            <span className="text-[10px] font-black uppercase text-muted-foreground">
                              {transfer?.created_at
                                ? new Date(
                                    transfer.created_at,
                                  ).toLocaleDateString()
                                : "-"}
                            </span>
                          </div>

                          <div className="flex items-center gap-2">
                            {transfer?.status !== "completed" && (
                              <Button
                                size="sm"
                                variant="outline"
                                className="rounded-full h-8"
                                onClick={() => {
                                  setSelectedTransferId(transfer.id);
                                  setIsQrModalOpen(true);
                                }}
                              >
                                <QrCode className="h-3 w-3 mr-1" />
                                QR Code
                              </Button>
                            )}

                            {transfer?.status === "pending" &&
                              transfer?.from_member_id ===
                                currentMember?.id && (
                                <Button
                                  size="sm"
                                  className="rounded-full h-8"
                                  disabled={isProcessing === transfer?.id}
                                  onClick={() =>
                                    handleRequestReview(transfer.id)
                                  }
                                >
                                  Request Review
                                </Button>
                              )}

                            {canApprove(transfer) && (
                              <div className="flex items-center gap-1">
                                <Button
                                  size="sm"
                                  className="rounded-full h-8 bg-emerald-600 hover:bg-emerald-700 text-white"
                                  disabled={isProcessing === transfer?.id}
                                  onClick={() => handleApprove(transfer.id)}
                                >
                                  Approve
                                </Button>
                                <Button
                                  size="sm"
                                  variant="destructive"
                                  className="rounded-full h-8"
                                  disabled={isProcessing === transfer?.id}
                                  onClick={() => handleReject(transfer.id)}
                                >
                                  Reject
                                </Button>
                              </div>
                            )}
                          </div>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                ))
              )}
            </div>
            <PaginationControls
              currentPage={transfersPage}
              totalPages={transfersTotal}
              onPageChange={setTransfersPage}
              pageSize={transfersPageSize}
              onPageSizeChange={setTransfersPageSize}
            />
          </TabsContent>

          <TabsContent
            value="history"
            className="mt-0 focus-visible:outline-none"
          >
            <Card className="rounded-[2.5rem] border-primary/5 shadow-sm overflow-hidden bg-white">
              <CardContent className="p-0">
                <div className="max-h-[60vh] overflow-y-auto custom-scrollbar">
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm text-left">
                      <thead className="text-[10px] uppercase font-black tracking-widest text-muted-foreground bg-slate-50 sticky top-0 z-10 shadow-sm">
                        <tr>
                          <th className="px-6 py-4">Action</th>
                          <th className="px-6 py-4">Entity</th>
                          <th className="px-6 py-4">Member</th>
                          <th className="px-6 py-4">Date</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {(activities || []).map((activity) => (
                          <tr
                            key={activity?.id}
                            className="hover:bg-slate-50/50 transition-colors"
                          >
                            <td className="px-6 py-4">
                              <Badge
                                variant={getActionBadgeVariant(
                                  activity?.action,
                                )}
                              >
                                {(activity?.action || "unknown").toUpperCase()}
                              </Badge>
                            </td>
                            <td className="px-6 py-4 font-bold capitalize">
                              {activity?.entity_type
                                ? activity.entity_type.replace(/_/g, " ")
                                : "Unknown"}
                            </td>
                            <td className="px-6 py-4 font-medium text-muted-foreground">
                              {activity?.member_name ||
                                activity?.member_id ||
                                "System"}
                            </td>
                            <td className="px-6 py-4 text-muted-foreground font-medium">
                              {activity?.created_at
                                ? new Date(activity.created_at).toLocaleString()
                                : "-"}
                            </td>
                          </tr>
                        ))}
                        {(!activities || activities.length === 0) && (
                          <tr>
                            <td
                              colSpan={4}
                              className="px-6 py-12 text-center text-muted-foreground italic"
                            >
                              No activity logs found.
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>

                {/* Pagination */}
                <PaginationControls
                  currentPage={activityPage}
                  totalPages={activityTotal}
                  onPageChange={setActivityPage}
                  pageSize={activityPageSize}
                  onPageSizeChange={setActivityPageSize}
                />
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
      {/* Bank QR Modal */}
      <Dialog open={isQrModalOpen} onOpenChange={setIsQrModalOpen}>
        <DialogContent className="max-w-md p-0 overflow-hidden border-none shadow-2xl bg-transparent">
          {selectedTransferId && (
            <SimpleTransferQrModal
              tenantId={tenantId}
              transferId={selectedTransferId}
              amount={
                transfers.find((t) => t.id === selectedTransferId)?.amount || 0
              }
              receiverName={
                members.find(
                  (m) =>
                    m.id ===
                    transfers.find((t) => t.id === selectedTransferId)
                      ?.to_member_id,
                )?.name || "Receiver"
              }
              onSuccess={() => {
                // Keep modal open so they can see "Request Sent" state
                loadData(true);
              }}
            />
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
