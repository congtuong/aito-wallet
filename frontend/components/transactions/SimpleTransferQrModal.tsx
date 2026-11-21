"use client";

import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Loader2, Send, CheckCircle2 } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import { PaymentLinks } from "@/components/transactions/parts/PaymentLinks";
import { QrModal } from "@/components/transactions/ui/qr-modal";
import { usePreferredBankApp } from "@/lib/hooks/use-preferred-bank-app";
import { formatVnd, paymentApi } from "@/lib/api";
import { isMissingBankConfigError } from "@/components/transactions/helpers/qr-bank-config";
import { useLocale } from "@/components/members/context/locale-context";
import type { BankTransferQRResponse } from "@/components/transactions/types/payment";

export interface SimpleTransferQrModalProps {
  tenantId: string;
  transferId: string;
  amount: number;
  receiverName: string;
  onSuccess?: () => void;
}

export function SimpleTransferQrModal({
  tenantId,
  transferId,
  amount,
  receiverName,
  onSuccess,
}: SimpleTransferQrModalProps) {
  const { t } = useLocale();
  const { preferredBankApp, save: savePreferredApp } = usePreferredBankApp();
  const [isGenerating, setIsGenerating] = useState(true);
  const [isProcessing, setIsProcessing] = useState(false);
  const [qrPayload, setQrPayload] = useState<string>("");
  const [status, setStatus] = useState<string>("pending");
  const [qrResponse, setQrResponse] = useState<BankTransferQRResponse | null>(
    null,
  );

  useEffect(() => {
    async function init() {
      setIsGenerating(true);
      try {
        const response = await paymentApi.createBankTransferRequest(tenantId, {
          transfer_id: transferId,
        });
        setStatus(response.status);
        setQrPayload(response.qr_payload ?? "");
        setQrResponse(response);
      } catch (error) {
        console.error(error);
        toast.error(
          isMissingBankConfigError(error)
            ? t("transfer.qr.toast.bankNotConfigured")
            : t("transfer.qr.toast.generateFailed"),
        );
      } finally {
        setIsGenerating(false);
      }
    }
    init();
  }, [tenantId, transferId, t]);

  const handleRequestReview = async () => {
    setIsProcessing(true);
    try {
      await paymentApi.requestReview(tenantId, transferId);
      toast.success(t("transfer.qr.toast.requestSent", { name: receiverName }));
      setStatus("progressing");
      onSuccess?.();
    } catch (error) {
      console.error(error);
      toast.error(t("transfer.qr.toast.requestFailed"));
    } finally {
      setIsProcessing(false);
    }
  };

  if (isGenerating) {
    return (
      <div className="flex flex-col items-center justify-center p-12 space-y-4">
        <Loader2 className="h-12 w-12 animate-spin text-primary opacity-20" />
        <p className="text-sm font-medium text-muted-foreground animate-pulse">
          {t("transfer.qr.generating")}
        </p>
      </div>
    );
  }

  const footer = (
    <>
      <div className="w-full space-y-4">
        {status === "pending" ? (
          <Button
            className="w-full h-14 rounded-2xl bg-primary text-primary-foreground font-bold text-lg shadow-xl shadow-primary/20 hover:scale-[1.02] active:scale-95 transition-colors"
            onClick={handleRequestReview}
            disabled={isProcessing}
          >
            {isProcessing ? (
              <Loader2 className="mr-2 h-5 w-5 animate-spin" />
            ) : (
              <Send className="mr-2 h-5 w-5" />
            )}
            {t("transfer.qr.sendRequest")}
          </Button>
        ) : (
          <div className="flex items-center justify-center gap-2 p-4 rounded-2xl bg-accent/10 text-accent border border-accent/20">
            <CheckCircle2 className="h-5 w-5" />
            <span className="font-bold">{t("transfer.qr.requestSent")}</span>
          </div>
        )}

        <p className="text-xs font-medium text-muted-foreground  px-4">
          {t("transfer.qr.footer")}
        </p>
      </div>
    </>
  );

  return (
    <QrModal
      // The host dialog owns open state and its close button; this component
      // must not stack a second, uncloseable dialog on top of it.
      embedded
      title={t("transfer.qr.scanToPay")}
      description={t("transfer.qr.transferAmount", {
        amount: formatVnd(amount),
        name: receiverName,
      })}
      amount={amount}
      recipient={{ name: receiverName }}
      qrPayload={qrPayload}
      qrSaveLabel={t("transfer.qr.saveQr")}
      paymentLinks={
        <PaymentLinks
          amount={amount}
          momoLink={qrResponse?.momo_link}
          defaultAppId={preferredBankApp}
          onAppSelected={savePreferredApp}
          bank={
            qrResponse?.bank_code
              ? {
                  bankCode: qrResponse.bank_code,
                  accountNumber: qrResponse.bank_account_number,
                  accountName: qrResponse.bank_account_name,
                  content: qrResponse.transfer_content,
                }
              : null
          }
        />
      }
      footer={footer}
    />
  );
}
