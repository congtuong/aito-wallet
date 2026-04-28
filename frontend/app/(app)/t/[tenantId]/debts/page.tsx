"use client";

import { use, useEffect, useState, useRef, useMemo } from "react";
import gsap from "gsap";
import {
  Receipt,
  Search,
  Loader2,
  ArrowRight,
  TrendingDown,
  User,
  QrCode,
  CheckCircle2,
  AlertCircle,
} from "lucide-react";
import { memberApi, transferApi, paymentApi, formatVnd } from "@/lib/api";
import { toast } from "sonner";
import type { MemberResponse, TransferResponse } from "@/lib/types";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/auth";
import { findCurrentTenantMember } from "@/lib/tenant-member";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { SimpleTransferQrModal } from "@/components/transactions/SimpleTransferQrModal";
import { PaginationControls } from "@/components/ui/pagination-controls";

export default function DebtsPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const { tenantId } = use(params);
  const { user } = useAuth();
  const containerRef = useRef<HTMLDivElement>(null);

  const [isLoading, setIsLoading] = useState(true);
  const [members, setMembers] = useState<MemberResponse[]>([]);
  const [transfers, setTransfers] = useState<TransferResponse[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [pageSize, setPageSize] = useState(5);

  const [selectedTransferId, setSelectedTransferId] = useState<string | null>(
    null,
  );
  const [isQrModalOpen, setIsQrModalOpen] = useState(false);
  const [isApproving, setIsApproving] = useState<string | null>(null);

  const currentMember = useMemo(
    () => findCurrentTenantMember(members, user?.id),
    [members, user?.id],
  );

  const loadData = async (silent = false) => {
    if (!silent) setIsLoading(true);
    try {
      const [mRes, tRes] = await Promise.all([
        memberApi.list(tenantId, 1, 100),
        transferApi.list(tenantId, page, pageSize),
      ]);
      setMembers(mRes.items);
      setTransfers(
        tRes.items.filter(
          (t) => t.status === "pending" || t.status === "progressing",
        ),
      );
      setTotalPages(tRes.pages);
    } catch (error) {
      console.error("Failed to load debts data", error);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [tenantId, page, pageSize]);

  useEffect(() => {
    if (!isLoading) {
      const ctx = gsap.context(() => {
        gsap.from(".animate-header", {
          y: -20,
          opacity: 0,
          duration: 0.6,
          ease: "power3.out",
        });
        gsap.from(".animate-summary", {
          y: 20,
          opacity: 0,
          duration: 0.6,
          delay: 0.2,
          ease: "power3.out",
        });
        gsap.from(".animate-list", {
          y: 20,
          opacity: 0,
          duration: 0.6,
          delay: 0.4,
          ease: "power3.out",
        });
      }, containerRef);
      return () => ctx.revert();
    }
  }, [isLoading]);

  const handleApprove = async (transferId: string) => {
    setIsApproving(transferId);
    try {
      await paymentApi.approvePayment(tenantId, transferId);
      toast.success("Transfer approved successfully");
      // Optimistically remove the approved transfer from the list
      setTransfers((prev) => prev.filter((t) => t.id !== transferId));
      loadData(true);
    } catch (error) {
      console.error(error);
      toast.error("Failed to approve transfer");
    } finally {
      setIsApproving(null);
    }
  };

  const getMemberName = (id: string) =>
    members.find((m) => m.id === id)?.name || "Unknown";

  const debts = useMemo(() => {
    const filtered = transfers.filter((t) => {
      if (!t.from_member_id) return false;
      const debtor = getMemberName(t.from_member_id).toLowerCase();
      const creditor = getMemberName(t.to_member_id).toLowerCase();
      const query = searchQuery.toLowerCase();
      return debtor.includes(query) || creditor.includes(query);
    });
    return filtered.sort((a, b) => b.amount - a.amount);
  }, [transfers, members, searchQuery]);

  const totalDebt = useMemo(
    () => debts.reduce((sum, t) => sum + t.amount, 0),
    [debts],
  );

  const myDebt = useMemo(() => {
    if (!currentMember) return 0;
    return transfers
      .filter((t) => t.from_member_id === currentMember.id)
      .reduce((sum, t) => sum + t.amount, 0);
  }, [transfers, currentMember]);

  if (isLoading) {
    return (
      <div className="flex h-[calc(100vh-8rem)] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  return (
    <div ref={containerRef} className="space-y-8 pb-20">
      {/* Header */}
      <div className="animate-header flex flex-col md:flex-row justify-between items-start md:items-center gap-6 bg-white p-8 rounded-[2.5rem] border border-primary/5 shadow-sm">
        <div className="space-y-1">
          <h1 className="text-4xl font-heading font-black tracking-tight text-foreground flex items-center gap-3">
            <Receipt className="h-8 w-8 text-primary" />
            Debt Registry
          </h1>
          <p className="text-muted-foreground font-medium">
            Overview of all pending peer-to-peer settlements in the group.
          </p>
        </div>

        <div className="relative w-full md:w-96">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Search by debtor or creditor..."
            className="pl-12 h-12 rounded-xl border-primary/5 bg-white shadow-sm"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>
      </div>

      {/* Summary Cards */}
      <div className="animate-summary grid grid-cols-1 md:grid-cols-3 gap-6">
        <Card className="rounded-[2rem] border-primary/5 shadow-sm bg-white overflow-hidden relative group">
          <div className="absolute top-0 right-0 p-4 opacity-10 group-hover:opacity-20 transition-opacity">
            <TrendingDown className="h-12 w-12 text-primary" />
          </div>
          <CardHeader className="pb-2">
            <CardDescription className="text-[10px] uppercase font-black tracking-widest">
              Total Group Debt
            </CardDescription>
            <CardTitle className="text-3xl font-black text-primary">
              {formatVnd(totalDebt)}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground font-medium">
              Across {debts.length} pending transfers
            </p>
          </CardContent>
        </Card>

        <Card className="rounded-[2rem] border-primary/5 shadow-sm bg-white overflow-hidden relative group">
          <div className="absolute top-0 right-0 p-4 opacity-10 group-hover:opacity-20 transition-opacity">
            <User className="h-12 w-12 text-indigo-600" />
          </div>
          <CardHeader className="pb-2">
            <CardDescription className="text-[10px] uppercase font-black tracking-widest">
              Your Outstanding Debt
            </CardDescription>
            <CardTitle className="text-3xl font-black text-indigo-600">
              {formatVnd(myDebt)}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground font-medium">
              {myDebt > 0
                ? "You have pending settlements to make."
                : "You're all clear!"}
            </p>
          </CardContent>
        </Card>

        <Card className="rounded-[2rem] border-primary/5 shadow-sm bg-indigo-600 text-white overflow-hidden relative group">
          <div className="absolute inset-0 bg-[url('https://www.transparenttextures.com/patterns/carbon-fibre.png')] opacity-10" />
          <CardHeader className="pb-2 relative z-10">
            <CardDescription className="text-[10px] uppercase font-black tracking-widest text-white/70">
              Awaiting Verification
            </CardDescription>
            <CardTitle className="text-3xl font-black">
              {debts.filter((d) => d.status === "progressing").length}
            </CardTitle>
          </CardHeader>
          <CardContent className="relative z-10">
            <p className="text-xs text-white/70 font-medium">
              Transfers currently being reviewed by recipients.
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Debt List */}
      <div className="animate-list space-y-4">
        <div className="max-h-[60vh] overflow-y-auto pr-2 custom-scrollbar space-y-4">
          {debts.length === 0 ? (
            <Card className="border-dashed border-2 p-20 text-center rounded-[2.5rem] bg-slate-50/50">
              <div className="flex flex-col items-center gap-4">
                <CheckCircle2 className="h-12 w-12 text-emerald-500/20" />
                <p className="text-muted-foreground font-medium italic">
                  No pending debts found. Everyone is settled!
                </p>
              </div>
            </Card>
          ) : (
            debts.map((debt) => (
              <Card
                key={debt.id}
                className="group hover:border-primary/20 hover:shadow-md transition-all rounded-[1.5rem] border-primary/5 overflow-hidden bg-white"
              >
                <CardContent className="p-0">
                  <div className="flex flex-col md:flex-row md:items-center justify-between p-6 gap-6">
                    <div className="flex items-center gap-6">
                      <div className="flex items-center gap-3">
                        <div className="h-12 w-12 rounded-xl bg-slate-100 flex items-center justify-center shrink-0">
                          <User className="h-6 w-6 text-slate-400" />
                        </div>
                        <div>
                          <p className="text-[10px] uppercase font-black tracking-widest text-muted-foreground leading-none mb-1">
                            Debtor
                          </p>
                          <p className="font-black text-lg">
                            {getMemberName(debt.from_member_id!)}
                          </p>
                        </div>
                      </div>

                      <ArrowRight className="h-5 w-5 text-muted-foreground/30 hidden md:block" />

                      <div className="flex items-center gap-3">
                        <div className="h-12 w-12 rounded-xl bg-primary/5 flex items-center justify-center shrink-0">
                          <User className="h-6 w-6 text-primary" />
                        </div>
                        <div>
                          <p className="text-[10px] uppercase font-black tracking-widest text-muted-foreground leading-none mb-1">
                            Creditor
                          </p>
                          <p className="font-black text-lg">
                            {getMemberName(debt.to_member_id)}
                          </p>
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center justify-between md:justify-end gap-8 flex-1">
                      <div className="text-right">
                        <p className="text-2xl font-black text-primary">
                          {formatVnd(debt.amount)}
                        </p>
                        <div className="flex items-center justify-end gap-2 mt-1">
                          <Badge
                            variant="outline"
                            className={`text-[9px] uppercase font-black px-2 py-0 h-5 ${
                              debt.status === "progressing"
                                ? "bg-blue-500/10 text-blue-600 border-blue-500/20"
                                : "bg-amber-500/10 text-amber-600 border-amber-500/20"
                            }`}
                          >
                            {debt.status}
                          </Badge>
                          <span className="text-[10px] text-muted-foreground font-medium uppercase tracking-tight truncate max-w-[120px]">
                            {debt.description || "Expense Share"}
                          </span>
                        </div>
                      </div>

                      <div className="flex items-center gap-3">
                        {/* Approve Action */}
                        {debt.status === "progressing" &&
                          (currentMember?.id === debt.to_member_id ||
                            currentMember?.role === "admin" ||
                            currentMember?.role === "owner") && (
                            <Button
                              className="h-12 md:px-6 rounded-xl bg-emerald-600 text-white font-bold shadow-lg shadow-emerald-600/20 hover:scale-105 transition-all shrink-0"
                              onClick={() => handleApprove(debt.id)}
                              disabled={isApproving === debt.id}
                            >
                              {isApproving === debt.id ? (
                                <Loader2 className="mr-2 h-5 w-5 animate-spin" />
                              ) : (
                                <CheckCircle2 className="mr-2 h-5 w-5" />
                              )}
                              <span className="hidden md:inline">Approve</span>
                            </Button>
                          )}

                        <Button
                          className="h-12 w-12 md:w-auto md:px-6 rounded-xl bg-primary text-primary-foreground font-bold shadow-lg shadow-primary/10 hover:scale-105 transition-transform shrink-0"
                          onClick={() => {
                            setSelectedTransferId(debt.id);
                            setIsQrModalOpen(true);
                          }}
                          disabled={
                            debt.status === "progressing" &&
                            currentMember?.id === debt.from_member_id
                          }
                        >
                          {debt.status === "progressing" &&
                          currentMember?.id === debt.from_member_id ? (
                            <Loader2 className="md:mr-2 h-5 w-5 animate-spin" />
                          ) : (
                            <QrCode className="md:mr-2 h-5 w-5" />
                          )}
                          <span className="hidden md:inline">
                            {debt.status === "progressing" &&
                            currentMember?.id === debt.from_member_id
                              ? "Awaiting Review"
                              : "Settle"}
                          </span>
                        </Button>
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))
          )}
        </div>

        <PaginationControls
          currentPage={page}
          totalPages={totalPages}
          onPageChange={setPage}
          pageSize={pageSize}
          onPageSizeChange={setPageSize}
        />
      </div>

      {/* QR Modal */}
      <Dialog open={isQrModalOpen} onOpenChange={setIsQrModalOpen}>
        <DialogContent className="max-w-md p-0 overflow-hidden border-none shadow-2xl bg-transparent">
          {selectedTransferId && (
            <SimpleTransferQrModal
              tenantId={tenantId}
              transferId={selectedTransferId}
              amount={
                transfers.find((t) => t.id === selectedTransferId)?.amount || 0
              }
              receiverName={getMemberName(
                transfers.find((t) => t.id === selectedTransferId)
                  ?.to_member_id || "",
              )}
              onSuccess={() => loadData(true)}
            />
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
