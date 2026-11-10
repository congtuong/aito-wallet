"use client";

import { CheckCircle2, Loader2, User, Wallet } from "lucide-react";
import { Button } from "@/components/members/ui/button";
import { Input } from "@/components/settings/ui/input";
import { formatVnd } from "@/lib/api";
import type { SettlementBatchResponse } from "@/components/members/types/settlement";

type Translate = (
  key: string,
  vars?: Record<string, string | number>,
) => string;

interface SettlementLoadingStateProps {
  t: Translate;
}

export function SettlementLoadingState({ t }: SettlementLoadingStateProps) {
  return (
    <div className="flex items-center gap-2 mt-2 text-sm text-muted-foreground">
      <Loader2 className="h-4 w-4 animate-spin" />
      {t('notifications.actions.settlement.loading')}
    </div>
  );
}

interface SettlementBatchSummaryProps {
  t: Translate;
  batch: SettlementBatchResponse;
}

export function SettlementBatchSummary({
  t,
  batch,
}: SettlementBatchSummaryProps) {
  return (
    <>
      {/* Header */}
      <div className="flex items-center gap-2 text-sm font-medium">
        <Wallet className="h-4 w-4 text-primary" />
        {t('notifications.actions.settlement.title')}
      </div>

      {/* Details */}
      <div className="space-y-1.5 text-sm">
        <div className="flex justify-between">
          <span className="text-muted-foreground">{t('notifications.actions.settlement.from')}</span>
          <span className="font-medium flex items-center gap-1">
            <User className="h-3 w-3" />
            {batch.from_member_name}
          </span>
        </div>
        <div className="flex justify-between">
          <span className="text-muted-foreground">{t('notifications.actions.settlement.amount')}</span>
          <span className="font-bold text-primary">{formatVnd(batch.remaining_amount)}</span>
        </div>
        <div className="text-xs text-muted-foreground">
          {batch.transfer_count}{' '}
          {t(
            batch.transfer_count === 1
              ? 'notifications.actions.settlement.transferOne'
              : 'notifications.actions.settlement.transfers',
          )}
        </div>
      </div>
    </>
  );
}

interface SettlementAlreadyPaidProps {
  t: Translate;
}

export function SettlementAlreadyPaid({ t }: SettlementAlreadyPaidProps) {
  return (
    <div className="flex items-center gap-2 text-sm text-accent font-medium">
      <CheckCircle2 className="h-4 w-4" />
      {t('notifications.actions.settlement.alreadyPaid')}
    </div>
  );
}

interface SettlementConfirmActionsProps {
  t: Translate;
  batch: SettlementBatchResponse;
  compact?: boolean;
  isConfirming: boolean;
  showPartial: boolean;
  partialAmount: string;
  onShowPartial: () => void;
  onPartialAmountChange: (value: string) => void;
  onConfirm: (amount: number) => void;
}

export function SettlementConfirmActions({
  t,
  batch,
  compact,
  isConfirming,
  showPartial,
  partialAmount,
  onShowPartial,
  onPartialAmountChange,
  onConfirm,
}: SettlementConfirmActionsProps) {
  return (
    <div className="space-y-2">
      <Button
        size="sm"
        className="w-full"
        onClick={() => onConfirm(batch.remaining_amount)}
        disabled={isConfirming}
      >
        {isConfirming ? (
          <>
            <Loader2 className="h-3.5 w-3.5 mr-1 animate-spin" />
            {t('notifications.actions.settlement.confirming')}
          </>
        ) : (
          t('notifications.actions.settlement.confirmPayment')
        )}
      </Button>

      {!compact && (
        <>
          {!showPartial ? (
            <Button
              size="sm"
              variant="outline"
              className="w-full"
              onClick={onShowPartial}
              disabled={isConfirming}
            >
              {t('notifications.actions.settlement.partialPayment')}
            </Button>
          ) : (
            <div className="flex gap-2">
              <Input
                type="number"
                id="settlement-partial-amount"
                aria-label={t('notifications.actions.settlement.paidAmount')}
                placeholder={t('notifications.actions.settlement.paidAmount')}
                value={partialAmount}
                onChange={(e) => onPartialAmountChange(e.target.value)}
                className="h-8 text-sm"
                min={1}
                max={batch.remaining_amount}
              />
              <Button
                size="sm"
                variant="outline"
                onClick={() => {
                  const amount = parseInt(partialAmount);
                  if (amount > 0 && amount <= batch.remaining_amount) {
                    onConfirm(amount);
                  }
                }}
                disabled={isConfirming || !partialAmount}
              >
                {t('common.confirm')}
              </Button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
