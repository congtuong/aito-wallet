"use client";

import { useEffect, useState } from "react";
import Image from "next/image";
import { toast } from "sonner";
import QRCode from "qrcode";
import { formatVnd, settlementApi } from "@/lib/api";
import type { SettlementQrResponse } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Loader2, X, CheckCircle2, Landmark } from "lucide-react";
import { useLocale } from "@/lib/locale-context";

interface SettlementQrModalProps {
  tenantId: string;
  toMemberId: string;
  toMemberName: string;
  totalAmount: number;
  transferCount: number;
  isCreditor: boolean;
  onClose: () => void;
  onSuccess: () => void;
}

export function SettlementQrModal({
  tenantId,
  toMemberId,
  toMemberName,
  totalAmount,
  transferCount,
  isCreditor,
  onClose,
  onSuccess,
}: SettlementQrModalProps) {
  const { t } = useLocale();
  const [isCreating, setIsCreating] = useState(true);
  const [isConfirming, setIsConfirming] = useState(false);
  const [isCancelling, setIsCancelling] = useState(false);
  const [qrResponse, setQrResponse] = useState<SettlementQrResponse | null>(null);
  const [qrDataUrl, setQrDataUrl] = useState<string | null>(null);

  useEffect(() => {
    async function init() {
      setIsCreating(true);
      try {
        const response = await settlementApi.create(tenantId, {
          to_member_id: toMemberId,
        });
        setQrResponse(response);

        if (response.qr_payload) {
          const dataUrl = await QRCode.toDataURL(response.qr_payload, {
            width: 400,
            margin: 2,
            color: {
              dark: "#0f172a",
              light: "#ffffff",
            },
          });
          setQrDataUrl(dataUrl);
        }
      } catch (error) {
        console.error(error);
        toast.error(t("settlement.qr.toast.createFailed"));
      } finally {
        setIsCreating(false);
      }
    }
    init();
  }, [tenantId, toMemberId, t]);

  const handleConfirm = async () => {
    if (!qrResponse) return;
    setIsConfirming(true);
    try {
      await settlementApi.confirm(tenantId, qrResponse.batch.id, totalAmount);
      toast.success(t("settlement.qr.toast.confirmed"));
      onSuccess();
      onClose();
    } catch (error) {
      console.error(error);
      toast.error(t("settlement.qr.toast.confirmFailed"));
    } finally {
      setIsConfirming(false);
    }
  };

  const handleCancel = async () => {
    if (!qrResponse) return;
    setIsCancelling(true);
    try {
      await settlementApi.cancel(tenantId, qrResponse.batch.id);
      toast.success(t("settlement.qr.toast.cancelled"));
      onSuccess();
      onClose();
    } catch (error) {
      console.error(error);
      toast.error(t("settlement.qr.toast.cancelFailed"));
    } finally {
      setIsCancelling(false);
    }
  };

  if (isCreating) {
    return (
      <div className="flex flex-col items-center justify-center p-12 space-y-4">
        <Loader2 className="h-12 w-12 animate-spin text-primary opacity-20" />
        <p className="text-sm font-medium text-muted-foreground animate-pulse">
          {t("settlement.qr.creating")}
        </p>
      </div>
    );
  }

  const batch = qrResponse?.batch;
  const bankDetails = qrResponse?.bank_details;
  const isPaid = batch?.status === "paid";

  return (
    <div className="flex flex-col items-center p-8 space-y-6 bg-card rounded-[2.5rem]">
      {/* Header */}
      <div className="w-full flex items-center justify-between">
        <h2 className="text-2xl font-black tracking-tight text-foreground">
          {t("settlement.qr.title")}
        </h2>
        <button
          onClick={onClose}
          className="h-8 w-8 rounded-full bg-muted flex items-center justify-center hover:bg-muted/80 transition-colors"
        >
          <X className="h-4 w-4 text-muted-foreground" />
        </button>
      </div>

      {/* Summary */}
      <div className="w-full text-center space-y-1">
        <p className="text-sm text-muted-foreground font-medium">
          {t("settlement.qr.summary", {
            count: transferCount,
            name: toMemberName,
          })}
        </p>
        <p className="text-3xl font-black text-primary">{formatVnd(totalAmount)}</p>
      </div>

      {isPaid ? (
        /* Paid State */
        <div className="flex flex-col items-center gap-3 p-6 rounded-2xl bg-emerald-500/10 border border-emerald-500/20 w-full">
          <CheckCircle2 className="h-10 w-10 text-emerald-600" />
          <span className="font-bold text-emerald-600">
            {t("settlement.qr.paid")}
          </span>
        </div>
      ) : (
        <>
          {/* QR Code */}
          <div className="relative group">
            <div className="absolute -inset-4 bg-gradient-to-tr from-primary/20 via-primary/5 to-primary/20 rounded-[3rem] blur-2xl group-hover:opacity-100 opacity-50 transition-opacity" />
            <div className="relative bg-white p-6 rounded-[2rem] shadow-2xl border border-primary/10">
              {qrDataUrl ? (
                <Image
                  src={qrDataUrl}
                  alt="VietQR Settlement"
                  width={300}
                  height={300}
                  className="rounded-xl"
                  unoptimized
                />
              ) : (
                <div className="w-[300px] h-[300px] flex items-center justify-center bg-muted rounded-xl">
                  <p className="text-xs text-muted-foreground">
                    {t("settlement.qr.missingQr")}
                  </p>
                </div>
              )}
            </div>
          </div>

          {/* Bank Details */}
          {bankDetails && (
            <div className="w-full p-4 rounded-2xl bg-muted/50 space-y-2">
              <div className="flex items-center gap-2 mb-2">
                <Landmark className="h-4 w-4 text-primary" />
                <span className="text-xs font-black uppercase tracking-widest text-muted-foreground">
                  {t("settlement.qr.bankInfo")}
                </span>
              </div>
              <p className="text-sm font-medium">
                {bankDetails.bank_account_name}
              </p>
              <p className="text-sm text-muted-foreground font-mono">
                {bankDetails.bank_account_number}
              </p>
            </div>
          )}

          {/* Actions */}
          <div className="w-full space-y-3">
            {isCreditor && (
              <Button
                className="w-full h-14 rounded-2xl bg-emerald-600 text-white font-bold text-lg shadow-xl shadow-emerald-600/20 hover:scale-[1.02] active:scale-95 transition-all"
                onClick={handleConfirm}
                disabled={isConfirming}
              >
                {isConfirming ? (
                  <Loader2 className="mr-2 h-5 w-5 animate-spin" />
                ) : (
                  <CheckCircle2 className="mr-2 h-5 w-5" />
                )}
                {t("settlement.qr.confirmPayment")}
              </Button>
            )}

            <Button
              variant="outline"
              className="w-full h-12 rounded-2xl font-bold border-primary/10 hover:bg-destructive/5 hover:text-destructive hover:border-destructive/20"
              onClick={handleCancel}
              disabled={isCancelling}
            >
              {isCancelling ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              ) : (
                <X className="mr-2 h-4 w-4" />
              )}
              {t("settlement.qr.cancel")}
            </Button>
          </div>
        </>
      )}

      <p className="text-[10px] text-center text-muted-foreground font-black uppercase tracking-[0.2em] px-4">
        {t("settlement.qr.footer")}
      </p>
    </div>
  );
}
