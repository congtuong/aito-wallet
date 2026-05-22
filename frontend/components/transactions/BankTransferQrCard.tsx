"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Image from "next/image";
import { toast } from "sonner";
import QRCode from "qrcode";
import { getPendingBankSettlementTransfers } from "@/lib/settlement-transfers";
import { formatVnd, paymentApi, bankConfigApi } from "@/lib/api";
import { isMissingBankConfigError } from "@/lib/qr-bank-config";
import type { BankTransferQRResponse, MemberResponse, TransferResponse, BankConfigResponse } from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Loader2, Copy, Landmark, Send, CheckCircle2, XCircle } from "lucide-react";
import { useLocale } from "@/lib/locale-context";

interface BankTransferQrCardProps {
  tenantId: string;
  members: MemberResponse[];
  transfers: TransferResponse[];
  currentTenantMember: MemberResponse | null;
  initialTransferId?: string;
  onSuccess?: () => void;
}

export function BankTransferQrCard({
  tenantId,
  members,
  transfers,
  currentTenantMember,
  initialTransferId,
  onSuccess,
}: BankTransferQrCardProps) {
  const { t } = useLocale();
  const [selectedTransferId, setSelectedTransferId] = useState("");
  const [isGeneratingTransferQr, setIsGeneratingTransferQr] = useState(false);
  const [isProcessingAction, setIsProcessingAction] = useState(false);
  const [transferQrResponse, setTransferQrResponse] =
    useState<BankTransferQRResponse | null>(null);
  const [transferQrDataUrl, setTransferQrDataUrl] = useState<string | null>(null);
  const [bankConfigs, setBankConfigs] = useState<BankConfigResponse[]>([]);
  const [selectedBankConfigId, setSelectedBankConfigId] = useState<string | null>(null);

  const pendingSettlementTransfers = useMemo(
    () => getPendingBankSettlementTransfers(transfers, currentTenantMember?.id),
    [currentTenantMember?.id, transfers],
  );
  const selectedSettlementTransfer = useMemo(
    () =>
      pendingSettlementTransfers.find((transfer) => transfer.id === selectedTransferId) ??
      null,
    [pendingSettlementTransfers, selectedTransferId],
  );

  useEffect(() => {
    if (initialTransferId) {
      const exists = pendingSettlementTransfers.some(
        (transfer) => transfer.id === initialTransferId,
      );
      if (exists) {
        setSelectedTransferId(initialTransferId);
      }
    }
  }, [pendingSettlementTransfers, initialTransferId]);

  useEffect(() => {
    bankConfigApi.list(tenantId).then(configs => {
      setBankConfigs(configs);
      const defaultConfig = configs.find(c => c.is_default);
      if (defaultConfig) setSelectedBankConfigId(defaultConfig.id);
    }).catch(() => {});
  }, [tenantId]);

  useEffect(() => {
    let isCancelled = false;

    async function renderQr() {
      if (!transferQrResponse?.qr_payload) {
        setTransferQrDataUrl(null);
        return;
      }

      try {
        const dataUrl = await QRCode.toDataURL(transferQrResponse.qr_payload, {
          width: 360,
          margin: 1,
        });
        if (!isCancelled) {
          setTransferQrDataUrl(dataUrl);
        }
      } catch (error) {
        console.error(error);
        if (!isCancelled) {
          toast.error("Failed to render Bank QR");
        }
      }
    }

    renderQr();

    return () => {
      isCancelled = true;
    };
  }, [transferQrResponse?.qr_payload]);

  const getMemberName = (currentMemberId: string | null) => {
    if (!currentMemberId) return "Unknown";
    return (
      members.find((member) => member.id === currentMemberId)?.name ??
      currentMemberId
    );
  };

  const copyText = useCallback(async (value: string, label: string) => {
    try {
      await navigator.clipboard.writeText(value);
      toast.success(`${label} copied`);
    } catch (error) {
      console.error(error);
      toast.error(`Failed to copy ${label.toLowerCase()}`);
    }
  }, []);

  const handleGenerateTransferQr = async () => {
    if (!selectedTransferId) {
      toast.error("Please choose a pending settlement transfer");
      return;
    }

    setIsGeneratingTransferQr(true);
    try {
      const response = await paymentApi.createBankTransferRequest(tenantId, {
        transfer_id: selectedTransferId,
        bank_config_id: selectedBankConfigId ?? undefined,
      });
      setTransferQrResponse(response);
      toast.success("Bank QR generated successfully");
    } catch (error) {
      console.error(error);
      toast.error(
        isMissingBankConfigError(error)
          ? t("transfer.qr.toast.bankNotConfigured")
          : t("transfer.qr.toast.settlementGenerateFailed"),
      );
    } finally {
      setIsGeneratingTransferQr(false);
    }
  };

  const getStatusVariant = (status: string) => {
    switch (status) {
      case "completed":
        return "secondary";
      case "verified":
        return "secondary";
      case "progressing":
        return "default";
      case "rejected":
        return "destructive";
      default:
        return "outline";
    }
  };

  const handleRequestReview = async () => {
    if (!transferQrResponse) return;
    setIsProcessingAction(true);
    try {
      const updated = await paymentApi.requestReview(tenantId, transferQrResponse.transfer_id);
      setTransferQrResponse((prev) => prev ? { ...prev, status: updated.status } : null);
      toast.success("Review request sent to receiver");
      onSuccess?.();
    } catch (error) {
      console.error(error);
      toast.error("Failed to request review");
    } finally {
      setIsProcessingAction(false);
    }
  };

  const handleApprove = async () => {
    if (!selectedTransferId) return;
    setIsProcessingAction(true);
    try {
      const updated = await paymentApi.approvePayment(tenantId, selectedTransferId);
      setTransferQrResponse((prev) => prev ? { ...prev, status: updated.status } : null);
      toast.success("Payment approved");
      onSuccess?.();
    } catch (error) {
      console.error(error);
      toast.error("Failed to approve payment");
    } finally {
      setIsProcessingAction(false);
    }
  };

  const handleReject = async () => {
    if (!selectedTransferId) return;
    setIsProcessingAction(true);
    try {
      const updated = await paymentApi.rejectPayment(tenantId, selectedTransferId);
      setTransferQrResponse((prev) => prev ? { ...prev, status: updated.status } : null);
      toast.success("Payment rejected");
      onSuccess?.();
    } catch (error) {
      console.error(error);
      toast.error("Failed to reject payment");
    } finally {
      setIsProcessingAction(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Landmark className="h-5 w-5" />
          Bank Transfer QR
        </CardTitle>
      </CardHeader>
      <CardContent className="max-w-full overflow-hidden">
        <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
          <div className="min-w-0 space-y-4">
            <div className="grid gap-4 md:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="settlementTransfer">Pending settlement *</Label>
                <Select
                  value={selectedTransferId}
                  onValueChange={setSelectedTransferId}
                >
                  <SelectTrigger id="settlementTransfer">
                    <SelectValue placeholder="Select pending transfer" />
                  </SelectTrigger>
                  <SelectContent>
                    {pendingSettlementTransfers.map((transfer) => (
                      <SelectItem key={transfer.id} value={transfer.id}>
                        {getMemberName(transfer.to_member_id)} · {formatVnd(transfer.amount)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                {pendingSettlementTransfers.length === 0 ? (
                  <p className="text-xs text-muted-foreground">
                    No pending Bank QR settlements are available for you.
                  </p>
                ) : null}
              </div>

              <div className="space-y-2 rounded-xl border bg-muted/20 p-3 text-sm">
                <p className="text-muted-foreground">Receiver</p>
                <p className="font-medium">
                  {selectedSettlementTransfer
                    ? getMemberName(selectedSettlementTransfer.to_member_id)
                    : "Select a transfer"}
                </p>
                <p className="text-muted-foreground">Amount</p>
                <p className="font-medium">
                  {selectedSettlementTransfer
                    ? formatVnd(selectedSettlementTransfer.amount)
                    : "-"}
                </p>
              </div>
            </div>

            {bankConfigs.length > 0 && (
              <div className="space-y-2">
                <Label htmlFor="bankConfig">Receiving account</Label>
                <Select
                  value={selectedBankConfigId ?? ""}
                  onValueChange={(value) => setSelectedBankConfigId(value || null)}
                >
                  <SelectTrigger id="bankConfig">
                    <SelectValue placeholder="Personal account" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="">Personal account</SelectItem>
                    {bankConfigs.map((config) => (
                      <SelectItem key={config.id} value={config.id}>
                        {config.bank_short_name} - {config.bank_account_number}
                        {config.is_default && " (Default)"}
                        {config.label && ` - ${config.label}`}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            )}

            <p className="text-xs text-muted-foreground">
              The backend generates `BM&lt;transfer_id&gt;` content from the selected
              settlement transfer, so the webhook can complete that exact debt.
            </p>

            <Button
              type="button"
              onClick={handleGenerateTransferQr}
              disabled={
                isGeneratingTransferQr ||
                pendingSettlementTransfers.length === 0 ||
                !currentTenantMember
              }
            >
              {isGeneratingTransferQr ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              ) : null}
              Generate VietQR
            </Button>
          </div>

          <div className="min-w-0 rounded-2xl border bg-muted/20 p-4 transition-all hover:bg-muted/30">
            {selectedSettlementTransfer ? (
              <div className="space-y-4">
                {transferQrResponse && transferQrDataUrl && (
                  <div className="overflow-hidden rounded-xl border bg-white p-4">
                    <Image
                      src={transferQrDataUrl}
                      alt="Generated Bank QR"
                      width={280}
                      height={280}
                      unoptimized
                      className="mx-auto h-auto w-full max-w-[280px]"
                    />
                  </div>
                )}

                <div className="space-y-3 text-sm">
                  <div>
                    <p className="text-muted-foreground">Receiver member</p>
                    <p className="font-medium">
                      {getMemberName(selectedSettlementTransfer.to_member_id)}
                    </p>
                  </div>
                  {transferQrResponse && (
                    <>
                      <div>
                        <p className="text-muted-foreground">Account name</p>
                        <p className="font-medium">{transferQrResponse.bank_account_name}</p>
                      </div>
                      <div>
                        <p className="text-muted-foreground">Account number</p>
                        <div className="flex items-center gap-2">
                          <p className="font-mono">{transferQrResponse.bank_account_number}</p>
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon"
                            onClick={() =>
                              copyText(
                                transferQrResponse.bank_account_number,
                                "Account number",
                              )
                            }
                          >
                            <Copy className="h-4 w-4" />
                          </Button>
                        </div>
                      </div>
                      <div>
                        <p className="text-muted-foreground">Bank BIN</p>
                        <p className="font-mono">{transferQrResponse.bank_bin}</p>
                      </div>
                      <div>
                        <p className="text-muted-foreground">Transfer content</p>
                        <div className="flex items-start gap-2">
                          <Textarea
                            readOnly
                            value={transferQrResponse.transfer_content}
                            className="min-h-[72px] font-mono"
                          />
                          <Button
                            type="button"
                            variant="outline"
                            size="icon"
                            onClick={() =>
                              copyText(
                                transferQrResponse.transfer_content,
                                "Transfer content",
                              )
                            }
                          >
                            <Copy className="h-4 w-4" />
                          </Button>
                        </div>
                      </div>
                    </>
                  )}
                  <div>
                    <p className="text-muted-foreground">Transfer status</p>
                    <Badge variant={getStatusVariant(selectedSettlementTransfer.status)}>
                      {selectedSettlementTransfer.status}
                    </Badge>
                  </div>
                  <div>
                    <p className="text-muted-foreground">Transfer reference</p>
                    <p className="break-all font-mono text-xs">{selectedSettlementTransfer.id}</p>
                  </div>
                  <div>
                    <p className="text-muted-foreground">Amount</p>
                    <p className="font-medium">{formatVnd(selectedSettlementTransfer.amount)}</p>
                  </div>

                  <div className="pt-2">
                    {selectedSettlementTransfer.status === "pending" && (
                      <Button
                        type="button"
                        variant="secondary"
                        className="w-full"
                        disabled={isProcessingAction || !transferQrResponse}
                        onClick={handleRequestReview}
                      >
                        {isProcessingAction ? (
                          <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                        ) : (
                          <Send className="mr-2 h-4 w-4" />
                        )}
                        Request receiver review
                      </Button>
                    )}

                    {selectedSettlementTransfer.status === "progressing" &&
                      currentTenantMember?.id === selectedSettlementTransfer.to_member_id && (
                        <div className="grid grid-cols-2 gap-2">
                          <Button
                            type="button"
                            variant="default"
                            disabled={isProcessingAction}
                            onClick={handleApprove}
                          >
                             {isProcessingAction ? (
                              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                            ) : (
                              <CheckCircle2 className="mr-2 h-4 w-4" />
                            )}
                            Confirm
                          </Button>
                          <Button
                            type="button"
                            variant="destructive"
                            disabled={isProcessingAction}
                            onClick={handleReject}
                          >
                            {isProcessingAction ? (
                              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                            ) : (
                              <XCircle className="mr-2 h-4 w-4" />
                            )}
                            Reject
                          </Button>
                        </div>
                      )}

                    {selectedSettlementTransfer.status === "progressing" &&
                      currentTenantMember?.id !== selectedSettlementTransfer.to_member_id && (
                        <div className="rounded-lg bg-primary/10 p-3 text-center text-xs font-medium text-primary">
                          Waiting for receiver confirmation...
                        </div>
                      )}
                  </div>
                </div>
              </div>
            ) : (
              <div className="flex h-full min-h-[260px] items-center justify-center text-center text-sm text-muted-foreground">
                Select one of your pending settlement transfers to generate a
                Bank QR.
              </div>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
