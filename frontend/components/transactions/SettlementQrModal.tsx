"use client";

import { useEffect, useState } from "react";
import Image from "next/image";
import { toast } from "sonner";
import QRCode from "qrcode";
import { formatVnd, settlementApi } from "@/lib/api";
import type { SettlementQrResponse, SettlementScope } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Loader2, X, CheckCircle2, Landmark, Banknote } from "lucide-react";
import { useLocale } from "@/lib/locale-context";

function parseAmountInput(value: string): number {
  const cleaned = value.replace(/[,.]/g, "");
  return parseInt(cleaned, 10) || 0;
}

interface SettlementQrModalProps {
  tenantId: string;
  toMemberId: string;
  toMemberName: string;
  totalAmount: number;
  transferCount: number;
  isCreditor: boolean;
  isDebtor?: boolean;
  onClose: () => void;
  onSuccess: () => void;
  batchId?: string;
  scope?: SettlementScope;
  fromMemberId?: string;
}

export function SettlementQrModal({
  tenantId,
  toMemberId,
  toMemberName,
  totalAmount,
  transferCount,
  isCreditor,
  isDebtor = false,
  onClose,
  onSuccess,
  batchId,
  scope = "participant",
  fromMemberId,
}: SettlementQrModalProps) {
  const { t } = useLocale();
  const [isCreating, setIsCreating] = useState(true);
  const [isConfirming, setIsConfirming] = useState(false);
  const [qrResponse, setQrResponse] = useState<SettlementQrResponse | null>(null);
  const [qrDataUrl, setQrDataUrl] = useState<string | null>(null);
  const [customAmount, setCustomAmount] = useState("");
  const [showCustomInput, setShowCustomInput] = useState(false);

  useEffect(() => {
    async function init() {
      setIsCreating(true);
      try {
        let response: SettlementQrResponse;
        if (batchId) {
          response = await settlementApi.get(tenantId, batchId, scope);
        } else {
          response = await settlementApi.create(tenantId, {
            to_member_id: toMemberId,
            from_member_id: fromMemberId || undefined,
          });
        }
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
  }, [tenantId, toMemberId, batchId, scope, t]);

  const handleConfirm = async (amount: number) => {
    if (!qrResponse || amount <= 0) return;
    setIsConfirming(true);
    try {
      await settlementApi.confirm(tenantId, qrResponse.batch.id, amount);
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
  const isMissingBankConfig = !qrDataUrl && !bankDetails;
  const isPaid = batch?.status === "paid" || (batch?.remaining_amount !== undefined && batch.remaining_amount <= 0);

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
        {batch && batch.paid_amount > 0 && (
          <p className="text-xs text-muted-foreground">
            {t("settlement.qr.alreadyPaid", { amount: formatVnd(batch.paid_amount) })}
          </p>
        )}
        <p className="text-3xl font-black text-primary">{formatVnd(batch?.remaining_amount ?? totalAmount)}</p>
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
              ) : isMissingBankConfig ? (
                <div className="flex h-[300px] w-[300px] flex-col items-center justify-center rounded-xl border border-dashed border-muted-foreground/30 bg-muted px-6 text-center">
                  <Landmark className="mb-3 h-8 w-8 text-muted-foreground" />
                  <p className="text-sm font-semibold text-foreground">
                    {t("settlement.qr.bankNotConfigured")}
                  </p>
                  <p className="mt-2 text-xs text-muted-foreground">
                    {t("settlement.qr.bankNotConfiguredHelp")}
                  </p>
                </div>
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
            {(isCreditor || isDebtor) && (
              <>
                <Button
                  className="w-full h-14 rounded-2xl bg-emerald-600 text-white font-bold text-lg shadow-xl shadow-emerald-600/20 hover:scale-[1.02] active:scale-95 transition-all"
                  onClick={() => handleConfirm(batch?.remaining_amount ?? totalAmount)}
                  disabled={isConfirming}
                >
                  {isConfirming ? (
                    <Loader2 className="mr-2 h-5 w-5 animate-spin" />
                  ) : (
                    <CheckCircle2 className="mr-2 h-5 w-5" />
                  )}
                  {isDebtor
                    ? t("settlement.qr.markFullPaid")
                    : t("settlement.qr.confirmFull")}
                </Button>

                {!showCustomInput ? (
                  <Button
                    variant="outline"
                    className="w-full h-12 rounded-2xl font-bold"
                    onClick={() => setShowCustomInput(true)}
                  >
                    <Banknote className="mr-2 h-4 w-4" />
                    {isDebtor
                      ? t("settlement.qr.markPartialPaid")
                      : t("settlement.qr.partialPayment")}
                  </Button>
                ) : (
                  <div className="space-y-2">
                    <div className="flex gap-2">
                      <Input
                        type="text"
                        inputMode="numeric"
                        placeholder={t("settlement.qr.enterAmount")}
                        value={customAmount}
                        onChange={(e) => setCustomAmount(e.target.value.replace(/[^\d]/g, ""))}
                        className="h-12 rounded-xl font-mono"
                      />
                      <Button
                        className="h-12 rounded-xl px-6 font-bold shrink-0"
                        onClick={() => handleConfirm(parseAmountInput(customAmount))}
                        disabled={isConfirming || parseAmountInput(customAmount) <= 0}
                      >
                        {isConfirming ? (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        ) : (
                          t("settlement.qr.apply")
                        )}
                      </Button>
                    </div>
                    {customAmount && parseAmountInput(customAmount) > 0 && (
                      <p className="text-xs text-muted-foreground">
                        {formatVnd(parseAmountInput(customAmount))}
                      </p>
                    )}
                    {(() => {
                      const remaining = batch?.remaining_amount ?? totalAmount;
                      const over = parseAmountInput(customAmount) - remaining;
                      if (customAmount && over > 0) {
                        return (
                          <div className="rounded-xl bg-amber-500/10 border border-amber-500/20 p-3 text-xs text-amber-700 dark:text-amber-300">
                            <p className="font-bold">{t("settlement.qr.overpaymentWarning")}</p>
                            <p className="mt-1">
                              {t("settlement.qr.creditCreated", {
                                amount: formatVnd(over),
                              })}
                            </p>
                          </div>
                        );
                      }
                      return null;
                    })()}
                  </div>
                )}
              </>
            )}
          </div>
        </>
      )}

      <p className="text-[10px] text-center text-muted-foreground font-black uppercase tracking-[0.2em] px-4">
        {isMissingBankConfig
          ? t("settlement.qr.bankNotConfiguredHelp")
          : t("settlement.qr.footer")}
      </p>
    </div>
  );
}
