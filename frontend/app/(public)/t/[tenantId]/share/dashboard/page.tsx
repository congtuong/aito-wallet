"use client";

import { useState, useEffect, useRef } from "react";
import { useParams, useRouter } from "next/navigation";
import {
  ghostApi,
  transferApi,
  paymentApi,
  settlementApi,
  formatVnd,
} from "@/lib/api";
import {
  MemberResponse,
  TransferResponse,
  BankTransferQRResponse,
  DebtPair,
} from "@/lib/types";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";
import {
  Wallet,
  ArrowUpRight,
  History,
  CheckCircle2,
  AlertCircle,
  LogOut,
  ArrowRight,
  RefreshCw,
  QrCode,
  X,
} from "lucide-react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog";
import { SettlementQrModal } from "@/components/transactions/SettlementQrModal";
import gsap from "gsap";
import QRCode from "qrcode";
import { PaginationControls } from "@/components/ui/pagination-controls";

export default function GhostDashboard() {
  const params = useParams();
  const router = useRouter();
  const tenantId = params.tenantId as string;

  const [member, setMember] = useState<MemberResponse | null>(null);
  const [transfers, setTransfers] = useState<TransferResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [pageSize, setPageSize] = useState(5);

  const [qrData, setQrData] = useState<BankTransferQRResponse | null>(null);
  const [isQrDialogOpen, setIsQrDialogOpen] = useState(false);
  const [isGeneratingQr, setIsGeneratingQr] = useState(false);

  const [debtPairs, setDebtPairs] = useState<DebtPair[]>([]);
  const [settlementTarget, setSettlementTarget] = useState<DebtPair | null>(
    null,
  );
  const [isSettlementModalOpen, setIsSettlementModalOpen] = useState(false);

  const containerRef = useRef<HTMLDivElement>(null);
  const statsRef = useRef<HTMLDivElement>(null);
  const pendingRef = useRef<HTMLDivElement>(null);
  const historyRef = useRef<HTMLDivElement>(null);

  const dataLoaded = useRef(false);

  useEffect(() => {
    if (dataLoaded.current) return;
    dataLoaded.current = true;
    loadData();
  }, [tenantId, page, pageSize]);

  useEffect(() => {
    if (!loading && containerRef.current) {
      const tl = gsap.timeline();
      tl.fromTo(
        statsRef.current,
        { opacity: 0, y: 20 },
        { opacity: 1, y: 0, duration: 0.6, ease: "power3.out" },
      )
        .fromTo(
          pendingRef.current,
          { opacity: 0, y: 20 },
          { opacity: 1, y: 0, duration: 0.6, ease: "power3.out" },
          "-=0.4",
        )
        .fromTo(
          historyRef.current,
          { opacity: 0, y: 20 },
          { opacity: 1, y: 0, duration: 0.6, ease: "power3.out" },
          "-=0.4",
        );
    }
  }, [loading]);

  async function loadData() {
    try {
      const me = await ghostApi.getMe(tenantId);
      setMember(me);

      const transfersData = await transferApi.list(tenantId, page, pageSize);
      setTransfers(transfersData.items);
      setTotalPages(transfersData.pages);

      settlementApi
        .debtPairs(tenantId)
        .then(setDebtPairs)
        .catch(() => {});
    } catch (err) {
      console.error(err);
      toast.error("Could not load data. Please log in again.");
      router.push(`/t/${tenantId}/share`);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }

  const handleRefresh = () => {
    setRefreshing(true);
    loadData();
    toast.success("Data updated successfully");
  };

  const handleGenerateQR = async (transferId: string) => {
    setIsGeneratingQr(true);
    setQrData(null); // Clear previous state to avoid rendering raw payload
    try {
      const response = await paymentApi.createBankTransferRequest(tenantId, {
        transfer_id: transferId,
      });

      // Use internal qrcode library to generate data URL from raw payload
      const qrImage = await QRCode.toDataURL(response.qr_payload, {
        width: 400,
        margin: 2,
        color: {
          dark: "#000000",
          light: "#ffffff",
        },
      });

      setQrData({
        ...response,
        qr_payload: qrImage,
      });
      setIsQrDialogOpen(true);
    } catch (err) {
      console.error("[Ghost] QR Generation Error:", err);
      toast.error("Could not generate payment QR. Please contact Admin.");
    } finally {
      setIsGeneratingQr(false);
    }
  };

  const handleMarkAsPaid = async (transferId: string) => {
    try {
      await paymentApi.requestReview(tenantId, transferId);
      toast.success("Verification request sent to Admin");
      loadData();
    } catch (err) {
      console.error("[Ghost] Mark as paid error:", err);
      toast.error("Could not send verification request. Please try again.");
    }
  };

  const handleApprove = async (transferId: string) => {
    try {
      await paymentApi.approvePayment(tenantId, transferId);
      toast.success("Transfer confirmed and completed");
      loadData();
    } catch (err) {
      console.error("[Ghost] Approve error:", err);
      toast.error("Could not confirm transfer. Please try again.");
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("accessToken");
    document.cookie = "token=; path=/; Max-Age=0";
    router.push(`/t/${tenantId}/share`);
  };

  const pendingDebts = transfers.filter(
    (t) => t.status !== "completed" && t.from_member_id === member?.id,
  );
  const pendingReceivables = transfers.filter(
    (t) => t.status !== "completed" && t.to_member_id === member?.id,
  );

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-screen bg-background">
        <div className="h-8 w-8 animate-spin border-4 border-primary border-t-transparent rounded-full mb-4" />
        <p className="text-muted-foreground animate-pulse">
          Loading dashboard...
        </p>
      </div>
    );
  }

  return (
    <div
      ref={containerRef}
      className="min-h-screen bg-background pb-20 selection:bg-primary/10"
    >
      {/* Premium Header */}
      <div className="sticky top-0 z-50 bg-background/80 backdrop-blur-md border-b border-primary/5">
        <div className="max-w-2xl mx-auto px-6 h-20 flex justify-between items-center">
          <div>
            <p className="text-[10px] uppercase tracking-[0.2em] text-muted-foreground font-bold">
              Member Portal
            </p>
            <h1 className="text-xl font-heading font-bold flex items-center">
              {member?.name || "Member"}
            </h1>
          </div>
          <div className="flex items-center space-x-2">
            <button
              onClick={handleRefresh}
              className={`w-10 h-10 rounded-full bg-primary/5 border border-primary/10 flex items-center justify-center hover:bg-primary/10 transition-all ${refreshing ? "animate-spin" : ""}`}
            >
              <RefreshCw className="h-4 w-4" />
            </button>
            <button
              onClick={handleLogout}
              className="w-10 h-10 rounded-full bg-primary/5 border border-primary/10 flex items-center justify-center hover:bg-destructive hover:text-destructive-foreground transition-all duration-300"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>

      <div className="max-w-2xl mx-auto px-6 py-8 space-y-10">
        {/* Balance Card */}
        <div ref={statsRef}>
          <Card className="border-primary/10 shadow-2xl shadow-primary/5 bg-primary p-8 rounded-[2.5rem] relative overflow-hidden group">
            <div className="absolute top-[-20%] right-[-10%] w-[50%] h-[150%] bg-white/5 skew-x-[-20deg] group-hover:translate-x-[-10%] transition-transform duration-1000" />
            <CardContent className="p-0 relative z-10 space-y-6">
              <div className="flex justify-between items-start">
                <div className="space-y-1">
                  <p className="text-primary-foreground/60 text-xs font-bold uppercase tracking-[0.2em]">
                    Available Balance
                  </p>
                  <h3 className="text-4xl lg:text-5xl font-heading font-bold text-primary-foreground tracking-tighter">
                    {formatVnd(member?.balance ?? 0)}
                  </h3>
                </div>
                <div className="h-14 w-14 rounded-2xl bg-white/10 backdrop-blur-md flex items-center justify-center">
                  <Wallet className="h-7 w-7 text-primary-foreground" />
                </div>
              </div>
              <div className="pt-4 border-t border-white/10 flex justify-between items-center text-primary-foreground/80 text-sm italic">
                <span>
                  Updated at{" "}
                  {new Date().toLocaleTimeString("en-US", {
                    hour: "2-digit",
                    minute: "2-digit",
                  })}
                </span>
                <span className="flex items-center">
                  Live{" "}
                  <div
                    className={`h-1.5 w-1.5 rounded-full bg-emerald-400 ml-2 ${refreshing ? "animate-ping" : "animate-pulse"}`}
                  />
                </span>
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Actionable Transfers */}
        <section ref={pendingRef} className="space-y-8">
          {/* Money to Pay */}
          <div className="space-y-4">
            <div className="flex items-center justify-between px-2">
              <h2 className="text-sm font-bold uppercase tracking-[0.2em] text-muted-foreground flex items-center">
                <AlertCircle className="h-4 w-4 mr-2" />
                Money to Pay ({pendingDebts.length})
              </h2>
            </div>

            <div className="space-y-4">
              {pendingDebts.map((transfer) => (
                <Card
                  key={transfer.id}
                  className="border-primary/5 shadow-lg shadow-primary/[0.02] bg-card rounded-3xl overflow-hidden group hover:border-primary/20 transition-all"
                >
                  <CardContent className="p-6">
                    <div className="flex justify-between items-start mb-6">
                      <div className="space-y-1">
                        <p className="font-heading font-bold text-lg leading-tight group-hover:text-primary transition-colors">
                          {transfer.description || "New Transaction"}
                        </p>
                        <p className="text-xs text-muted-foreground font-medium uppercase tracking-wider">
                          Pay to:{" "}
                          <span className="text-foreground font-bold">
                            {transfer.to_member_name}
                          </span>
                        </p>
                        <p className="text-[10px] text-muted-foreground/60 font-medium">
                          {new Date(transfer.created_at).toLocaleDateString(
                            "en-US",
                            { day: "numeric", month: "long" },
                          )}
                        </p>
                      </div>
                      <div className="text-right">
                        <p className="text-xl font-bold tracking-tight text-destructive">
                          -{formatVnd(transfer.amount)}
                        </p>
                        <span className="text-[10px] font-black uppercase bg-destructive/10 text-destructive px-2 py-0.5 rounded-full">
                          {transfer.status === "progressing"
                            ? "Verifying"
                            : "Unmatched"}
                        </span>
                      </div>
                    </div>
                    <div className="grid grid-cols-2 gap-3">
                      <Button
                        className="h-12 rounded-xl bg-primary text-primary-foreground hover:bg-primary/90 font-bold"
                        onClick={() => handleGenerateQR(transfer.id)}
                        disabled={
                          isGeneratingQr || transfer.status === "progressing"
                        }
                      >
                        {isGeneratingQr ? "Creating..." : "Scan QR"}
                      </Button>
                      <Button
                        variant="outline"
                        className="h-12 rounded-xl border-primary/10 hover:bg-primary/5 font-bold"
                        onClick={() => handleMarkAsPaid(transfer.id)}
                        disabled={transfer.status === "progressing"}
                      >
                        {transfer.status === "progressing"
                          ? "Awaiting Approval"
                          : "I have paid"}
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ))}

              {pendingDebts.length === 0 && (
                <div className="text-center py-10 bg-card/50 rounded-[2.5rem] border border-dashed border-primary/10">
                  <div className="h-16 w-16 rounded-full bg-emerald-500/5 flex items-center justify-center mx-auto mb-3">
                    <CheckCircle2 className="h-8 w-8 text-emerald-500/40" />
                  </div>
                  <p className="text-muted-foreground font-medium text-sm">
                    No debts to pay!
                  </p>
                </div>
              )}
            </div>
          </div>

          {/* Settle All Debts */}
          {debtPairs.length > 0 && (
            <div className="space-y-4">
              <div className="flex items-center justify-between px-2">
                <h2 className="text-sm font-bold uppercase tracking-[0.2em] text-muted-foreground flex items-center">
                  <Wallet className="h-4 w-4 mr-2" />
                  Settle All ({debtPairs.length})
                </h2>
              </div>

              <div className="space-y-3">
                {debtPairs.map((pair) => (
                  <Card
                    key={pair.to_member_id}
                    className="border-primary/5 shadow-lg shadow-primary/[0.02] bg-card rounded-3xl overflow-hidden group hover:border-primary/20 transition-all"
                  >
                    <CardContent className="p-5">
                      <div className="flex items-center justify-between gap-4">
                        <div className="min-w-0">
                          <p className="font-heading font-bold text-lg truncate">
                            {pair.to_member_name}
                          </p>
                          <p className="text-xs text-muted-foreground font-medium">
                            {pair.transfer_count} transfer
                            {pair.transfer_count > 1 ? "s" : ""}
                          </p>
                        </div>
                        <div className="flex items-center gap-3 shrink-0">
                          <p className="text-xl font-black text-primary tracking-tight">
                            {formatVnd(pair.total_amount)}
                          </p>
                          <Button
                            className="h-10 px-4 rounded-xl bg-primary text-primary-foreground font-bold shadow-lg shadow-primary/10 hover:scale-105 transition-transform"
                            onClick={() => {
                              setSettlementTarget(pair);
                              setIsSettlementModalOpen(true);
                            }}
                          >
                            <QrCode className="h-4 w-4" />
                          </Button>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            </div>
          )}

          {/* Money to Receive */}
          {pendingReceivables.length > 0 && (
            <div className="space-y-4">
              <div className="flex items-center justify-between px-2">
                <h2 className="text-sm font-bold uppercase tracking-[0.2em] text-muted-foreground flex items-center">
                  <ArrowUpRight className="h-4 w-4 mr-2" />
                  Money to Receive ({pendingReceivables.length})
                </h2>
              </div>

              <div className="space-y-3">
                {pendingReceivables.map((transfer) => (
                  <Card
                    key={transfer.id}
                    className="border-primary/5 bg-emerald-500/[0.02] rounded-2xl overflow-hidden"
                  >
                    <CardContent className="p-4 flex justify-between items-center group/card">
                      <div className="space-y-1">
                        <p className="font-bold text-sm">
                          {transfer.description || "Receivable"}
                        </p>
                        <p className="text-[10px] text-muted-foreground uppercase tracking-widest">
                          From:{" "}
                          <span className="text-foreground font-bold">
                            {transfer.from_member_name}
                          </span>
                        </p>
                        <p className="text-[9px] text-muted-foreground/60">
                          {new Date(transfer.created_at).toLocaleDateString()}
                        </p>
                      </div>
                      <div className="flex items-center gap-3">
                        <div className="text-right">
                          <p className="text-sm font-bold text-emerald-600">
                            +{formatVnd(transfer.amount)}
                          </p>
                          <span className="text-[9px] font-black uppercase bg-emerald-500/10 text-emerald-600 px-2 py-0.5 rounded-full">
                            {transfer.status === "progressing"
                              ? "Verifying"
                              : "Pending"}
                          </span>
                        </div>
                        <Button
                          size="icon"
                          variant="ghost"
                          className="h-10 w-10 rounded-xl bg-emerald-500/5 text-emerald-600 hover:bg-emerald-500/10 transition-all opacity-0 group-hover/card:opacity-100"
                          onClick={() => handleGenerateQR(transfer.id)}
                          disabled={isGeneratingQr}
                          title="Show QR for this transfer"
                        >
                          <QrCode className="h-4 w-4" />
                        </Button>
                        {transfer.status === "progressing" && (
                          <Button
                            size="sm"
                            variant="outline"
                            className="h-10 px-4 rounded-xl border-emerald-500/20 text-emerald-600 hover:bg-emerald-500/5 font-bold animate-in fade-in slide-in-from-right-2"
                            onClick={() => handleApprove(transfer.id)}
                          >
                            I have received
                          </Button>
                        )}
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            </div>
          )}
        </section>

        {/* Full History */}
        <section ref={historyRef} className="space-y-4">
          <h2 className="text-sm font-bold uppercase tracking-[0.2em] text-muted-foreground px-2 flex items-center">
            <History className="h-4 w-4 mr-2" />
            Transaction History
          </h2>
          <Card className="border-primary/5 bg-card/50 backdrop-blur-sm rounded-[2.5rem] overflow-hidden">
            <CardContent className="p-2 space-y-1">
              <div className="max-h-[40vh] overflow-y-auto pr-2 custom-scrollbar space-y-1">
                {transfers.map((t, idx) => (
                  <div
                    key={t.id}
                    className="group flex items-center justify-between p-4 rounded-2xl hover:bg-primary/[0.03] transition-all cursor-pointer"
                  >
                    <div className="flex items-center space-x-4">
                      <div
                        className={`h-10 w-10 rounded-xl flex items-center justify-center ${t.status === "completed" ? "bg-emerald-500/5 text-emerald-500" : "bg-amber-500/5 text-amber-500"}`}
                      >
                        <ArrowUpRight className="h-5 w-5" />
                      </div>
                      <div>
                        <p className="font-bold text-sm leading-none mb-1 group-hover:text-primary transition-colors">
                          {t.description || "Transaction"}
                        </p>
                        <p className="text-[10px] text-muted-foreground uppercase tracking-widest font-black">
                          {t.from_member_id === member?.id
                            ? `To: ${t.to_member_name}`
                            : `From: ${t.from_member_name}`}
                        </p>
                      </div>
                    </div>
                    <div className="text-right">
                      <p
                        className={`font-bold text-sm ${t.status === "completed" ? "text-foreground" : "text-muted-foreground"}`}
                      >
                        {t.from_member_id === member?.id ? "-" : "+"}
                        {formatVnd(t.amount)}
                      </p>
                      <p className="text-[9px] text-muted-foreground">
                        {new Date(t.created_at).toLocaleDateString()}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
              {transfers.length === 0 && (
                <p className="text-center py-12 text-muted-foreground italic text-sm">
                  No transaction history found
                </p>
              )}
            </CardContent>
            <div className="p-4 border-t border-primary/5">
              <PaginationControls
                currentPage={page}
                totalPages={totalPages}
                onPageChange={setPage}
                pageSize={pageSize}
                onPageSizeChange={setPageSize}
              />
            </div>
          </Card>
        </section>
      </div>

      {/* QR Dialog */}
      <Dialog open={isQrDialogOpen} onOpenChange={setIsQrDialogOpen}>
        <DialogContent className="sm:max-w-md rounded-3xl border-none">
          <DialogHeader>
            <DialogTitle className="text-center text-2xl font-heading">
              Bank Transfer
            </DialogTitle>
            <DialogDescription className="text-center">
              {qrData?.receiver_member_id === member?.id
                ? "Show this QR to the sender so they can transfer money to you."
                : "Use your banking app to scan the QR code below."}
            </DialogDescription>
          </DialogHeader>
          <div className="flex flex-col items-center justify-center p-6 space-y-6">
            <div className="bg-white p-4 rounded-2xl shadow-inner border border-primary/5">
              {qrData?.qr_payload && (
                <img
                  src={qrData.qr_payload}
                  alt="Payment QR Code"
                  className="w-64 h-64 object-contain"
                />
              )}
            </div>
            <div className="text-center space-y-2">
              <p className="text-2xl font-bold font-heading">
                {formatVnd(qrData?.amount ?? 0)}
              </p>
              <p className="text-sm font-medium text-muted-foreground italic">
                Content: {qrData?.transfer_content}
              </p>
            </div>
            <div className="w-full pt-4 space-y-2">
              <div className="flex justify-between text-sm">
                <span className="text-muted-foreground">Bank</span>
                <span className="font-bold">{qrData?.bank_account_name}</span>
              </div>
              <div className="flex justify-between text-sm">
                <span className="text-muted-foreground">Account Number</span>
                <span className="font-bold">{qrData?.bank_account_number}</span>
              </div>
            </div>
          </div>
          <Button
            onClick={() => setIsQrDialogOpen(false)}
            className="w-full h-12 rounded-xl"
          >
            Close
          </Button>
        </DialogContent>
      </Dialog>

      {/* Settlement QR Modal */}
      <Dialog
        open={isSettlementModalOpen}
        onOpenChange={setIsSettlementModalOpen}
      >
        <DialogContent className="max-w-md p-0 overflow-hidden border-none shadow-2xl bg-transparent">
          {settlementTarget && (
            <SettlementQrModal
              tenantId={tenantId}
              toMemberId={settlementTarget.to_member_id}
              toMemberName={settlementTarget.to_member_name}
              totalAmount={settlementTarget.total_amount}
              transferCount={settlementTarget.transfer_count}
              isCreditor={
                member?.id === settlementTarget.to_member_id ||
                member?.role === "admin" ||
                member?.role === "owner"
              }
              onClose={() => {
                setIsSettlementModalOpen(false);
                setSettlementTarget(null);
              }}
              onSuccess={() => {
                loadData();
              }}
            />
          )}
        </DialogContent>
      </Dialog>

      {/* Mobile Bottom Footer */}
      <div className="fixed bottom-6 inset-x-6 z-40 bg-foreground text-background h-16 rounded-3xl shadow-2xl flex items-center justify-between px-8 border border-white/10 lg:hidden">
        <span className="text-sm font-bold tracking-tight">
          Your debt details
        </span>
        <ArrowRight className="h-5 w-5 animate-bounce-x" />
      </div>
    </div>
  );
}
