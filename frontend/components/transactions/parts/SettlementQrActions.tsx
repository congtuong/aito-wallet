"use client";

import { Banknote, CheckCircle2, Loader2 } from "lucide-react";
import { formatVnd } from "@/lib/api";
import { Button } from "@/components/members/ui/button";
import { Input } from "@/components/settings/ui/input";
import { parseAmountInput } from "./settlement-amount";
import type { Translate } from "./translate";

export interface SettlementOverpaymentWarningProps {
  customAmount: string;
  remainingAmount: number;
  t: Translate;
}

export function SettlementOverpaymentWarning({
  customAmount,
  remainingAmount,
  t,
}: SettlementOverpaymentWarningProps) {
  const over = parseAmountInput(customAmount) - remainingAmount;
  if (!customAmount || over <= 0) return null;

  return (
    <div className="rounded-xl bg-accent/10 border border-accent/20 p-3 text-xs text-accent">
      <p className="font-bold">
        {t("settlement.qr.overpaymentWarning")}
      </p>
      <p className="mt-1">
        {t("settlement.qr.creditCreated", {
          amount: formatVnd(over),
        })}
      </p>
    </div>
  );
}

export interface SettlementQrConfirmActionsProps {
  isDebtor: boolean;
  isConfirming: boolean;
  showCustomInput: boolean;
  customAmount: string;
  remainingAmount: number;
  onConfirmFull: () => void;
  onShowCustomInput: () => void;
  onCustomAmountChange: (value: string) => void;
  onConfirmCustom: (amount: number) => void;
  t: Translate;
}

export function SettlementQrConfirmActions({
  isDebtor,
  isConfirming,
  showCustomInput,
  customAmount,
  remainingAmount,
  onConfirmFull,
  onShowCustomInput,
  onCustomAmountChange,
  onConfirmCustom,
  t,
}: SettlementQrConfirmActionsProps) {
  return (
    <>
      <Button
        className="w-full h-14 rounded-2xl bg-accent text-accent-foreground font-bold text-lg shadow-xl shadow-accent/20 hover:scale-[1.02] active:scale-95 transition-colors"
        onClick={onConfirmFull}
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
          onClick={onShowCustomInput}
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
              id="settlement-custom-amount"
              aria-label={t("settlement.qr.enterAmount")}
              inputMode="numeric"
              placeholder={t("settlement.qr.enterAmount")}
              value={customAmount}
              onChange={(e) =>
                onCustomAmountChange(e.target.value.replace(/[^\d]/g, ""))
              }
              className="h-12 rounded-xl font-mono"
            />
            <Button
              className="h-12 rounded-xl px-6 font-bold shrink-0"
              onClick={() => onConfirmCustom(parseAmountInput(customAmount))}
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
          <SettlementOverpaymentWarning
            customAmount={customAmount}
            remainingAmount={remainingAmount}
            t={t}
          />
        </div>
      )}
    </>
  );
}

export interface SettlementQrActionFooterProps
  extends SettlementQrConfirmActionsProps {
  footerLabel: string;
}

export function SettlementQrActionFooter({
  footerLabel,
  ...actions
}: SettlementQrActionFooterProps) {
  return (
    <>
      <div className="w-full space-y-3">
        <SettlementQrConfirmActions {...actions} />
      </div>
      <p className="text-xs font-medium text-muted-foreground  px-4 mt-4">
        {footerLabel}
      </p>
    </>
  );
}

export interface SettlementQrFooterNoteProps {
  label: string;
}

export function SettlementQrFooterNote({ label }: SettlementQrFooterNoteProps) {
  return (
    <p className="text-xs font-medium text-muted-foreground  px-4">
      {label}
    </p>
  );
}
