'use client';

import { useRef, useEffect, useState, useCallback } from 'react';
import gsap from 'gsap';
import { E } from '@/lib/motion/tokens';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Loader2, CheckCircle2, Wallet, User } from 'lucide-react';
import { settlementApi } from '@/lib/api';
import { formatVnd } from '@/lib/api';
import { useLocale } from '@/lib/locale-context';
import { toast } from 'sonner';
import type { NotificationActionProps } from '../types';
import type { SettlementBatchResponse } from '@/lib/types';

export function SettlementConfirmAction({ notification, onActionComplete, compact }: NotificationActionProps) {
  const { t } = useLocale();
  const [batch, setBatch] = useState<SettlementBatchResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isConfirming, setIsConfirming] = useState(false);
  const [showPartial, setShowPartial] = useState(false);
  const [partialAmount, setPartialAmount] = useState('');
  const containerRef = useRef<HTMLDivElement>(null);

  const batchId = notification.notif_metadata?.batch_id as string | undefined;
  const tenantId = notification.tenant_id;

  useEffect(() => {
    if (!batchId) return;
    let cancelled = false;
    async function fetchBatch() {
      try {
        const response = await settlementApi.get(tenantId, batchId!);
        if (!cancelled) {
          setBatch(response.batch);
        }
      } catch {
        toast.error(t('notifications.toast.actionError', { label: 'settlement' }));
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    }
    fetchBatch();
    return () => { cancelled = true; };
  }, [tenantId, batchId, t]);

  // GSAP entrance animation
  useEffect(() => {
    if (isLoading || !containerRef.current) return;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        containerRef.current,
        { opacity: 0, y: 16, scale: 0.95 },
        { opacity: 1, y: 0, scale: 1, duration: 0.4, ease: E.expo },
      );
    });
    return () => ctx.revert();
  }, [isLoading]);

  const handleConfirm = useCallback(async (amount: number) => {
    if (!batchId) return;
    setIsConfirming(true);
    try {
      await settlementApi.confirm(tenantId, batchId, amount);
      toast.success(t('notifications.toast.actionSuccess', { label: t('notifications.actions.settlement.confirmPayment') }));
      onActionComplete(notification.id);
    } catch {
      toast.error(t('notifications.toast.actionError', { label: t('notifications.actions.settlement.confirmPayment') }));
    } finally {
      setIsConfirming(false);
    }
  }, [tenantId, batchId, notification.id, onActionComplete, t]);

  // Guard: need batch_id
  if (!batchId) return null;

  if (isLoading) {
    return (
      <div className="flex items-center gap-2 mt-2 text-sm text-muted-foreground">
        <Loader2 className="h-4 w-4 animate-spin" />
        {t('notifications.actions.settlement.loading')}
      </div>
    );
  }

  if (!batch) return null;

  const isPaid = batch.status === 'paid';

  return (
    <div ref={containerRef} className="mt-3 p-3 rounded-xl bg-muted/50 border border-primary/10 space-y-3">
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
          {batch.transfer_count} {t('notifications.actions.settlement.transfers')}
        </div>
      </div>

      {/* Actions */}
      {isPaid ? (
        <div className="flex items-center gap-2 text-sm text-emerald-600 font-medium">
          <CheckCircle2 className="h-4 w-4" />
          {t('notifications.actions.settlement.alreadyPaid')}
        </div>
      ) : (
        <div className="space-y-2">
          <Button
            size="sm"
            className="w-full"
            onClick={() => handleConfirm(batch.remaining_amount)}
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
                  onClick={() => setShowPartial(true)}
                  disabled={isConfirming}
                >
                  {t('notifications.actions.settlement.partialPayment')}
                </Button>
              ) : (
                <div className="flex gap-2">
                  <Input
                    type="number"
                    placeholder={t('notifications.actions.settlement.paidAmount')}
                    value={partialAmount}
                    onChange={(e) => setPartialAmount(e.target.value)}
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
                        handleConfirm(amount);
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
      )}
    </div>
  );
}
