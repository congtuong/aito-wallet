"use client";

import { useState, useEffect } from "react";
import { useParams, useRouter } from "next/navigation";
import {
  ghostApi,
  transferApi,
  paymentApi,
  settlementApi,
  formatVnd,
} from "@/lib/api";
import {
  captureShareTokenFromUrl,
  getShareToken,
  clearShareToken,
} from "@/lib/share-token";
import { MemberResponse, TransferResponse, DebtPair } from "@/lib/types";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { EmptyState } from "@/components/ui/empty-state";
import { QrModal } from "@/components/ui/qr-modal";
import { MemberInitialAvatar } from "@/components/ui/member-initial-avatar";
import { PaginationControls } from "@/components/ui/pagination-controls";
import { SettlementQrModal } from "@/components/transactions/SettlementQrModal";
import QuickSignUpCard from "@/components/ghost/QuickSignUpCard";
import { GhostCalendarSection } from "@/components/ghost/GhostCalendarSection";
import { NumberTicker } from "@/components/motion/NumberTicker";
import { TabTransition } from "@/components/motion/TabTransition";
import { isMissingBankConfigError } from "@/lib/qr-bank-config";
import { toast } from "sonner";
import {
  Wallet,
  History,
  CheckCircle2,
  AlertCircle,
  LogOut,
  RefreshCw,
  QrCode,
  ChevronDown,
  ArrowUpRight,
  HandCoins,
} from "lucide-react";
import { useLocale } from "@/lib/locale-context";

export default function GhostDashboard() {
  const params = useParams();
  const router = useRouter();
  const tenantId = params.tenantId as string;
  const { t } = useLocale();

  const [member, setMember] = useState<MemberResponse | null>(null);
  const [transfers, setTransfers] = useState<TransferResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [pageSize, setPageSize] = useState(5);

  const [qrTransfer, setQrTransfer] = useState<TransferResponse | null>(null);
  const [qrPayload, setQrPayload] = useState("");
  const [isQrDialogOpen, setIsQrDialogOpen] = useState(false);
  const [isGeneratingQr, setIsGeneratingQr] = useState(false);

  const [debtPairs, setDebtPairs] = useState<DebtPair[]>([]);
  const [settlementTarget, setSettlementTarget] = useState<DebtPair | null>(
    null,
  );
  const [isSettlementModalOpen, setIsSettlementModalOpen] = useState(false);

  useEffect(() => {
    captureShareTokenFromUrl(tenantId);
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tenantId, page, pageSize]);

  async function loadData() {
    const shareToken = getShareToken(tenantId);
    try {
      const me = await ghostApi.getMe(tenantId, shareToken);
      setMember(me);

      const transfersData = await transferApi.list(tenantId, page, pageSize);
      setTransfers(transfersData.items);
      setTotalPages(transfersData.pages);

      settlementApi
        .debtPairs(tenantId)
        .then(setDebtPairs)
        .catch(() => {});
    } catch (err: unknown) {
      console.error(err);
      const error = err as { status?: number };
      if (error?.status === 401) {
        clearShareToken(tenantId);
        toast.error(t("events.subscribe.invalidLink"));
      } else {
        toast.error(t("ghost.portal.couldNotLoad"));
      }
      router.push(`/t/${tenantId}/share`);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }

  const handleRefresh = () => {
    setRefreshing(true);
    loadData();
    toast.success(t("ghost.portal.dataUpdated"));
  };

  const handleGenerateQR = async (transfer: TransferResponse) => {
    setIsGeneratingQr(true);
    setQrTransfer(transfer);
    setQrPayload("");
    try {
      const response = await paymentApi.createBankTransferRequest(tenantId, {
        transfer_id: transfer.id,
      });
      setQrPayload(response.qr_payload);
      setIsQrDialogOpen(true);
    } catch (err) {
      console.error("[Ghost] QR Generation Error:", err);
      toast.error(
        isMissingBankConfigError(err)
          ? t("ghost.portal.bankNotConfigured")
          : t("ghost.portal.couldNotGenerateQr"),
      );
    } finally {
      setIsGeneratingQr(false);
    }
  };

  const handleMarkAsPaid = async (transferId: string) => {
    try {
      await paymentApi.requestReview(tenantId, transferId);
      toast.success(t("ghost.portal.verificationSent"));
      loadData();
    } catch (err) {
      console.error("[Ghost] Mark as paid error:", err);
      toast.error(t("ghost.portal.couldNotSendVerification"));
    }
  };

  const handleApprove = async (transferId: string) => {
    try {
      await paymentApi.approvePayment(tenantId, transferId);
      toast.success(t("ghost.portal.transferConfirmed"));
      loadData();
    } catch (err) {
      console.error("[Ghost] Approve error:", err);
      toast.error(t("ghost.portal.couldNotConfirm"));
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("accessToken");
    document.cookie = "token=; path=/; Max-Age=0";
    router.push(`/t/${tenantId}/share`);
  };

  const pendingDebts = transfers.filter(
    (tr) => tr.status !== "completed" && tr.from_member_id === member?.id,
  );
  const pendingReceivables = transfers.filter(
    (tr) => tr.status !== "completed" && tr.to_member_id === member?.id,
  );

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-screen bg-background">
        <div className="h-8 w-8 animate-spin border-4 border-primary border-t-transparent rounded-full mb-4" />
        <p className="text-muted-foreground animate-pulse">
          {t("ghost.portal.loadingDashboard")}
        </p>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background selection:bg-primary/10">
      {/* Header — single, clearly bordered bar. */}
      <header className="sticky top-0 z-50 bg-background border-b-2 border-border">
        <div className="max-w-2xl mx-auto px-6 h-16 flex justify-between items-center gap-4">
          <div className="min-w-0">
            <p className="text-xs text-muted-foreground font-medium">
              {t("ghost.portal.memberPortal")}
            </p>
            <h1 className="text-base font-heading font-semibold truncate">
              {member?.name || "Member"}
            </h1>
          </div>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <button
                type="button"
                aria-label={t("ghost.portal.menuAria")}
                className="rounded-full outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
              >
                <MemberInitialAvatar name={member?.name} size="md" />
              </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="min-w-[180px]">
              <DropdownMenuItem onSelect={handleRefresh} disabled={refreshing}>
                <RefreshCw
                  className={`h-4 w-4 ${refreshing ? "animate-spin" : ""}`}
                />
                {t("ghost.portal.refresh")}
              </DropdownMenuItem>
              <DropdownMenuItem onSelect={handleLogout}>
                <LogOut className="h-4 w-4" />
                {t("ghost.portal.signOut")}
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 lg:px-6 py-4 lg:py-6 space-y-4 lg:space-y-0 lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)] lg:gap-6 lg:items-start">
        {/* Hero balance card — emerald surface, amount + name only.
         *  Spans both columns on lg+ so the big number reads as the page hero. */}
        <Card className="border-2 border-primary bg-primary text-primary-foreground rounded-xl overflow-hidden lg:col-span-2">
          <CardContent className="p-5 lg:p-6">
            <p className="text-xs font-medium text-primary-foreground/70">
              {t("ghost.portal.availableBalance")}
            </p>
            <h2 className="mt-2 text-5xl lg:text-6xl font-serif tabular-nums tracking-tight">
              <NumberTicker value={member?.balance ?? 0} format={formatVnd} />
            </h2>
            <p className="mt-4 text-sm text-primary-foreground/80">
              {t("ghost.portal.updatedAt")}{" "}
              {new Date().toLocaleTimeString("en-US", {
                hour: "2-digit",
                minute: "2-digit",
              })}
            </p>
          </CardContent>
        </Card>

        {/* LEFT column on lg+ — narrow stack of money + history.
         *  On mobile: stacks above the calendar in source order. */}
        <div className="space-y-4 lg:space-y-5">
          {/* Quick sign-up — contract unchanged. */}
          <QuickSignUpCard
            memberName={member?.name ?? ""}
            memberPhone={member?.phone}
            memberUserId={member?.user_id}
            tenantId={tenantId}
          />

          {/* Actionable transfers — Tabs inside a bordered Card. */}
          <Card className="border-2 border-border rounded-xl">
            <CardContent className="p-0">
              <div className="px-4 lg:px-5 pt-4 lg:pt-5 pb-3 border-b border-border flex items-center gap-2">
                <AlertCircle className="h-4 w-4 text-muted-foreground" />
                <h3 className="text-sm font-semibold text-foreground">
                  {t("ghost.portal.actionable")}
                </h3>
              </div>
              <Tabs defaultValue="pay" className="w-full">
                <TabsList className="w-full grid grid-cols-2 h-11 p-1 bg-muted border-b border-border rounded-none">
                  <TabsTrigger
                    value="pay"
                    className="rounded-lg data-[state=active]:bg-background data-[state=active]:text-foreground text-sm font-medium"
                  >
                    {t("ghost.portal.moneyToPay")}
                    <span className="ml-2 text-xs text-muted-foreground tabular-nums">
                      {pendingDebts.length}
                    </span>
                  </TabsTrigger>
                  <TabsTrigger
                    value="receive"
                    className="rounded-lg data-[state=active]:bg-background data-[state=active]:text-foreground text-sm font-medium"
                  >
                    {t("ghost.portal.moneyToReceive")}
                    <span className="ml-2 text-xs text-muted-foreground tabular-nums">
                      {pendingReceivables.length}
                    </span>
                  </TabsTrigger>
                </TabsList>

                <TabsContent value="pay" className="mt-0">
                  <TabTransition tabKey="pay">
                    {pendingDebts.length > 0 ? (
                      <ul className="divide-y divide-border">
                        {pendingDebts.map((transfer) => (
                          <li key={transfer.id} className="p-5">
                            <div className="flex justify-between items-start gap-3">
                              <div className="space-y-1 min-w-0">
                                <p className="font-semibold text-base leading-tight">
                                  {transfer.description ||
                                    t("ghost.portal.newTransaction")}
                                </p>
                                <p className="text-sm text-muted-foreground">
                                  {t("ghost.portal.payTo")}{" "}
                                  <span className="text-foreground font-medium">
                                    {transfer.to_member_name}
                                  </span>
                                </p>
                                <p className="text-xs text-muted-foreground">
                                  {new Date(
                                    transfer.created_at,
                                  ).toLocaleDateString("en-US", {
                                    day: "numeric",
                                    month: "long",
                                  })}
                                </p>
                              </div>
                              <div className="text-right shrink-0">
                                <p className="text-lg font-semibold tabular-nums text-destructive">
                                  -{formatVnd(transfer.amount)}
                                </p>
                                <span className="mt-1 inline-block text-xs font-medium bg-destructive/10 text-destructive px-2 py-0.5 rounded-md">
                                  {transfer.status === "progressing"
                                    ? t("ghost.portal.verifying")
                                    : t("ghost.portal.unmatched")}
                                </span>
                              </div>
                            </div>
                            <div className="mt-4 grid grid-cols-2 gap-2">
                              <Button
                                className="h-10 rounded-lg"
                                onClick={() => handleGenerateQR(transfer)}
                                disabled={
                                  isGeneratingQr ||
                                  transfer.status === "progressing"
                                }
                              >
                                {isGeneratingQr &&
                                qrTransfer?.id === transfer.id
                                  ? t("ghost.portal.creating")
                                  : t("ghost.portal.scanQr")}
                              </Button>
                              <Button
                                variant="outline"
                                className="h-10 rounded-lg"
                                onClick={() => handleMarkAsPaid(transfer.id)}
                                disabled={transfer.status === "progressing"}
                              >
                                {transfer.status === "progressing"
                                  ? t("ghost.portal.awaitingApproval")
                                  : t("ghost.portal.iHavePaid")}
                              </Button>
                            </div>
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <EmptyState
                        icon={<CheckCircle2 className="h-8 w-8" />}
                        title={t("ghost.portal.noDebts")}
                      />
                    )}
                  </TabTransition>
                </TabsContent>

                <TabsContent value="receive" className="mt-0">
                  <TabTransition tabKey="receive" direction="back">
                    {pendingReceivables.length > 0 ? (
                      <ul className="divide-y divide-border">
                        {pendingReceivables.map((transfer) => (
                          <li
                            key={transfer.id}
                            className="p-5 flex justify-between items-center gap-3"
                          >
                            <div className="space-y-1 min-w-0">
                              <p className="font-semibold text-base truncate">
                                {transfer.description ||
                                  t("ghost.portal.receivable")}
                              </p>
                              <p className="text-sm text-muted-foreground">
                                {t("ghost.portal.from")}{" "}
                                <span className="text-foreground font-medium">
                                  {transfer.from_member_name}
                                </span>
                              </p>
                              <p className="text-xs text-muted-foreground">
                                {new Date(
                                  transfer.created_at,
                                ).toLocaleDateString()}
                              </p>
                            </div>
                            <div className="flex items-center gap-3 shrink-0">
                              <div className="text-right">
                                <p className="text-base font-semibold text-accent tabular-nums">
                                  +{formatVnd(transfer.amount)}
                                </p>
                                <span className="mt-1 inline-block text-xs font-medium bg-accent/10 text-accent px-2 py-0.5 rounded-md">
                                  {transfer.status === "progressing"
                                    ? t("ghost.portal.verifying")
                                    : t("ghost.portal.pending")}
                                </span>
                              </div>
                              <Button
                                size="icon"
                                variant="outline"
                                className="h-9 w-9 rounded-lg"
                                onClick={() => handleGenerateQR(transfer)}
                                disabled={isGeneratingQr}
                                aria-label={t("ghost.portal.showQr")}
                                title={t("ghost.portal.showQr")}
                              >
                                <QrCode className="h-4 w-4" />
                              </Button>
                              {transfer.status === "progressing" && (
                                <Button
                                  size="sm"
                                  variant="outline"
                                  className="h-9 px-3 rounded-lg"
                                  onClick={() => handleApprove(transfer.id)}
                                >
                                  {t("ghost.portal.iHaveReceived")}
                                </Button>
                              )}
                            </div>
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <EmptyState
                        icon={<ArrowUpRight className="h-8 w-8" />}
                        title={t("ghost.portal.noReceivables")}
                      />
                    )}
                  </TabTransition>
                </TabsContent>
              </Tabs>
            </CardContent>
          </Card>

          {/* History — moved here from the bottom of the page; sits
           *  directly under the actionable transfers card. */}
          <Card className="border-2 border-border rounded-xl">
            <CardContent className="p-0">
              <div className="px-4 lg:px-5 pt-4 lg:pt-5 pb-3 border-b border-border flex items-center gap-2">
                <History className="h-4 w-4 text-muted-foreground" />
                <h3 className="text-sm font-semibold text-foreground">
                  {t("ghost.portal.transactionHistory")}
                </h3>
                <span className="text-xs text-muted-foreground tabular-nums">
                  {transfers.length}
                </span>
              </div>
              {transfers.length === 0 ? (
                <EmptyState
                  icon={<History className="h-8 w-8" />}
                  title={t("ghost.portal.noHistory")}
                />
              ) : (
                <>
                  <ul className="divide-y divide-border">
                    {transfers.map((tItem) => {
                      const isOutgoing = tItem.from_member_id === member?.id;
                      const sign = isOutgoing ? "-" : "+";
                      const amountColor =
                        tItem.status === "completed"
                          ? "text-foreground"
                          : "text-muted-foreground";
                      return (
                        <li
                          key={tItem.id}
                          className="px-5 py-4 flex items-center justify-between gap-3"
                        >
                          <div className="flex items-center gap-3 min-w-0">
                            <div
                              className={`h-9 w-9 rounded-lg flex items-center justify-center shrink-0 ${
                                tItem.status === "completed"
                                  ? "bg-emerald-500/10 text-emerald-600"
                                  : "bg-amber-500/10 text-amber-600"
                              }`}
                            >
                              <ArrowUpRight className="h-4 w-4" />
                            </div>
                            <div className="min-w-0">
                              <p className="font-medium text-sm leading-tight truncate">
                                {tItem.description ||
                                  t("ghost.portal.transaction")}
                              </p>
                              <p className="text-xs text-muted-foreground">
                                {isOutgoing
                                  ? `${t("ghost.portal.to")}: ${tItem.to_member_name}`
                                  : `${t("ghost.portal.from")}: ${tItem.from_member_name}`}
                              </p>
                            </div>
                          </div>
                          <div className="text-right shrink-0">
                            <p
                              className={`text-sm font-semibold tabular-nums ${amountColor}`}
                            >
                              {sign}
                              {formatVnd(tItem.amount)}
                            </p>
                            <p className="text-xs text-muted-foreground tabular-nums">
                              {new Date(tItem.created_at).toLocaleDateString()}
                            </p>
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                  <div className="px-5 py-4 border-t border-border">
                    <PaginationControls
                      currentPage={page}
                      totalPages={totalPages}
                      onPageChange={setPage}
                      pageSize={pageSize}
                      onPageSizeChange={setPageSize}
                    />
                  </div>
                </>
              )}
            </CardContent>
          </Card>

          {/* Settle-all pairs — own bordered Card. */}
          {debtPairs.length > 0 && (
            <Card className="border-2 border-border rounded-xl">
              <CardContent className="p-0">
                <div className="px-4 lg:px-5 pt-4 lg:pt-5 pb-3 border-b border-border flex items-center gap-2">
                  <Wallet className="h-4 w-4 text-muted-foreground" />
                  <h3 className="text-sm font-semibold text-foreground">
                    {t("ghost.portal.settleAll")}
                  </h3>
                  <span className="text-xs text-muted-foreground tabular-nums">
                    {debtPairs.length}
                  </span>
                </div>
                <ul className="divide-y divide-border">
                  {debtPairs.map((pair) => (
                    <li
                      key={pair.to_member_id}
                      className="p-5 flex items-center justify-between gap-4"
                    >
                      <div className="min-w-0 flex items-center gap-3">
                        <MemberInitialAvatar
                          name={pair.to_member_name}
                          size="md"
                        />
                        <div className="min-w-0">
                          <p className="font-semibold text-base truncate">
                            {pair.to_member_name}
                          </p>
                          <p className="text-sm text-muted-foreground">
                            {t("ghost.portal.transfers", {
                              count: pair.transfer_count,
                            })}
                          </p>
                        </div>
                      </div>
                      <div className="flex items-center gap-3 shrink-0">
                        <p className="text-base font-semibold text-foreground tabular-nums">
                          {formatVnd(pair.total_amount)}
                        </p>
                        <Button
                          className="h-10 px-3 rounded-lg"
                          onClick={() => {
                            setSettlementTarget(pair);
                            setIsSettlementModalOpen(true);
                          }}
                          aria-label={t("ghost.portal.showQr")}
                        >
                          <HandCoins className="h-4 w-4 mr-1" />
                          {t("ghost.portal.settleAll")}
                        </Button>
                      </div>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          )}
        </div>

        {/* RIGHT column on lg+ — calendar gets the wider half so each day
         *  cell has enough horizontal room to show event titles without
         *  truncation. On mobile this stacks below the left column. */}
        <div className="space-y-4 lg:space-y-5">
          <GhostCalendarSection tenantId={tenantId} />
        </div>

        <p className="text-center text-xs text-muted-foreground py-2 lg:col-span-2">
          {t("ghost.portal.live")}
        </p>
      </main>

      {/* Payment QR — shared QrModal primitive. */}
      <QrModal
        open={isQrDialogOpen}
        onOpenChange={setIsQrDialogOpen}
        title={t("ghost.portal.bankTransfer")}
        description={
          qrTransfer?.to_member_id === member?.id
            ? t("ghost.portal.qrSenderDesc")
            : t("ghost.portal.qrReceiverDesc")
        }
        amount={qrTransfer?.amount ?? null}
        recipient={
          qrTransfer?.to_member_name
            ? { name: qrTransfer.to_member_name }
            : null
        }
        qrPayload={qrPayload}
      />

      {/* Settlement — existing domain primitive. */}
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
    </div>
  );
}
