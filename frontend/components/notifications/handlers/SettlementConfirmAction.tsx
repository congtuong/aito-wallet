'use client';

import { useRef, useEffect, useState, useCallback } from 'react';
import gsap from 'gsap';
import { whenMotionAllowed } from '@/components/motion/when-motion-allowed';
import { E } from '@/lib/motion/tokens';
import { settlementApi } from '@/lib/api';
import { newIdempotencyKey } from '@/lib/api/http';
import { useLocale } from '@/components/members/context/locale-context';
import { toast } from 'sonner';
import type { NotificationActionProps } from '../types';
import type { SettlementBatchResponse } from '@/components/members/types/settlement';
import {
  SettlementLoadingState,
  SettlementBatchSummary,
  SettlementAlreadyPaid,
  SettlementConfirmActions,
} from './parts/SettlementConfirmParts';

export function SettlementConfirmAction({ notification, onActionComplete, compact }: NotificationActionProps) {
  const { t } = useLocale();
  const [batch, setBatch] = useState<SettlementBatchResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isConfirming, setIsConfirming] = useState(false);
  const [showPartial, setShowPartial] = useState(false);
  const [partialAmount, setPartialAmount] = useState('');
  const containerRef = useRef<HTMLDivElement>(null);

  const batchId = notification.notif_metadata?.batch_id;
  const tenantId = notification.tenant_id;
  // `onActionComplete` is a new function on every parent render, so the
  // paid-state effect below must fire at most once per notification — or a
  // refresh of the notification list would loop forever.
  const reportedPaidRef = useRef(false);
  // One key per card: a retried confirm must replay, not apply twice.
  const confirmKeyRef = useRef(newIdempotencyKey());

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
  useEffect(() => whenMotionAllowed(() => {
    if (isLoading || !containerRef.current) return;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        containerRef.current,
        { opacity: 0, y: 16, scale: 0.95 },
        { opacity: 1, y: 0, scale: 1, duration: 0.4, ease: E.expo },
      );
    });
    return () => ctx.revert();
  }), [isLoading]);

  // The already-paid state is terminal: report completion once the batch is
  // known to be paid, so the notification is marked as handled instead of
  // staying actionable-looking.
  const isPaid = batch?.status === 'paid';
  useEffect(() => {
    if (!isPaid || reportedPaidRef.current) return;
    reportedPaidRef.current = true;
    onActionComplete(notification.id);
  }, [isPaid, notification.id, onActionComplete]);

  const handleConfirm = useCallback(async (amount: number) => {
    if (!batchId) return;
    setIsConfirming(true);
    try {
      await settlementApi.confirm(
        tenantId,
        batchId,
        amount,
        notification.id,
        confirmKeyRef.current,
      );
      confirmKeyRef.current = newIdempotencyKey();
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
    return <SettlementLoadingState t={t} />;
  }

  if (!batch) return null;

  return (
    <div ref={containerRef} className="mt-3 p-3 rounded-xl bg-muted/50 border border-primary/10 space-y-3">
      <SettlementBatchSummary t={t} batch={batch} />

      {/* Actions */}
      {isPaid ? (
        <SettlementAlreadyPaid t={t} />
      ) : (
        <SettlementConfirmActions
          t={t}
          batch={batch}
          compact={compact}
          isConfirming={isConfirming}
          showPartial={showPartial}
          partialAmount={partialAmount}
          onShowPartial={() => setShowPartial(true)}
          onPartialAmountChange={setPartialAmount}
          onConfirm={handleConfirm}
        />
      )}
    </div>
  );
}
