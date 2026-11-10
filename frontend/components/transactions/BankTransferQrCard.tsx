"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import type { Dispatch, SetStateAction } from "react";
import { toast } from "sonner";
import QRCode from "qrcode";
import { getPendingBankSettlementTransfers } from "@/components/members/helpers/settlement-transfers";
import { paymentApi, bankConfigApi } from "@/lib/api";
import { isMissingBankConfigError } from "@/components/transactions/helpers/qr-bank-config";
import type { BankTransferQRResponse } from "@/components/transactions/types/payment";
import type { MemberResponse } from "@/components/members/types/member";
import type { TransferResponse } from "@/components/transactions/types/transfer";
import type { BankConfigResponse } from "@/components/transactions/types/bank-config";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import { Landmark } from "lucide-react";
import { useLocale } from "@/components/members/context/locale-context";
import { BankTransferFormPanel } from "./parts/BankTransferFormPanel";
import { BankQrPanel } from "./parts/BankQrPanel";

type TransferQrResponseSetter = Dispatch<
  SetStateAction<BankTransferQRResponse | null>
>;
type ProcessingFlagSetter = Dispatch<SetStateAction<boolean>>;

async function requestTransferReview(
  tenantId: string,
  transferQrResponse: BankTransferQRResponse | null,
  setTransferQrResponse: TransferQrResponseSetter,
  setIsProcessingAction: ProcessingFlagSetter,
  onSuccess?: () => void,
) {
  if (!transferQrResponse) return;
  setIsProcessingAction(true);
  try {
    const updated = await paymentApi.requestReview(
      tenantId,
      transferQrResponse.transfer_id,
    );
    setTransferQrResponse((prev) =>
      prev ? { ...prev, status: updated.status } : null,
    );
    toast.success("Review request sent to receiver");
    onSuccess?.();
  } catch (error) {
    console.error(error);
    toast.error("Failed to request review");
  } finally {
    setIsProcessingAction(false);
  }
}

async function approveTransferPayment(
  tenantId: string,
  selectedTransferId: string,
  setTransferQrResponse: TransferQrResponseSetter,
  setIsProcessingAction: ProcessingFlagSetter,
  onSuccess?: () => void,
) {
  if (!selectedTransferId) return;
  setIsProcessingAction(true);
  try {
    const updated = await paymentApi.approvePayment(
      tenantId,
      selectedTransferId,
    );
    setTransferQrResponse((prev) =>
      prev ? { ...prev, status: updated.status } : null,
    );
    toast.success("Payment approved");
    onSuccess?.();
  } catch (error) {
    console.error(error);
    toast.error("Failed to approve payment");
  } finally {
    setIsProcessingAction(false);
  }
}

async function rejectTransferPayment(
  tenantId: string,
  selectedTransferId: string,
  setTransferQrResponse: TransferQrResponseSetter,
  setIsProcessingAction: ProcessingFlagSetter,
  onSuccess?: () => void,
) {
  if (!selectedTransferId) return;
  setIsProcessingAction(true);
  try {
    const updated = await paymentApi.rejectPayment(
      tenantId,
      selectedTransferId,
    );
    setTransferQrResponse((prev) =>
      prev ? { ...prev, status: updated.status } : null,
    );
    toast.success("Payment rejected");
    onSuccess?.();
  } catch (error) {
    console.error(error);
    toast.error("Failed to reject payment");
  } finally {
    setIsProcessingAction(false);
  }
}

export interface BankTransferQrCardProps {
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

  const handleRequestReview = () =>
    requestTransferReview(
      tenantId,
      transferQrResponse,
      setTransferQrResponse,
      setIsProcessingAction,
      onSuccess,
    );

  const handleApprove = () =>
    approveTransferPayment(
      tenantId,
      selectedTransferId,
      setTransferQrResponse,
      setIsProcessingAction,
      onSuccess,
    );

  const handleReject = () =>
    rejectTransferPayment(
      tenantId,
      selectedTransferId,
      setTransferQrResponse,
      setIsProcessingAction,
      onSuccess,
    );

  const canGenerate =
    pendingSettlementTransfers.length > 0 && Boolean(currentTenantMember);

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
          <BankTransferFormPanel
            members={members}
            pendingSettlementTransfers={pendingSettlementTransfers}
            selectedTransferId={selectedTransferId}
            onSelectTransfer={setSelectedTransferId}
            selectedSettlementTransfer={selectedSettlementTransfer}
            bankConfigs={bankConfigs}
            selectedBankConfigId={selectedBankConfigId}
            onSelectBankConfig={setSelectedBankConfigId}
            isGeneratingTransferQr={isGeneratingTransferQr}
            canGenerate={canGenerate}
            onGenerate={handleGenerateTransferQr}
          />

          <BankQrPanel
            members={members}
            selectedTransfer={selectedSettlementTransfer}
            qrResponse={transferQrResponse}
            qrDataUrl={transferQrDataUrl}
            isProcessingAction={isProcessingAction}
            currentMemberId={currentTenantMember?.id}
            onCopyText={copyText}
            onRequestReview={handleRequestReview}
            onApprove={handleApprove}
            onReject={handleReject}
          />
        </div>
      </CardContent>
    </Card>
  );
}
