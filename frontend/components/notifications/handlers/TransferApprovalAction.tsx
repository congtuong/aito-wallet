'use client';

import { useRef, useEffect, useState, useCallback } from 'react';
import gsap from 'gsap';
import { whenMotionAllowed } from '@/components/motion/when-motion-allowed';
import { E } from '@/lib/motion/tokens';
import { notificationApi } from '@/lib/api';
import { useLocale } from '@/components/members/context/locale-context';
import { toast } from 'sonner';
import type { NotificationActionProps } from '../types';
import {
  TransferApprovalButtons,
  TransferApprovalConfirm,
  type TransferConfirmState,
} from './parts/TransferApprovalParts';

export function TransferApprovalAction({ notification, onActionComplete, compact }: NotificationActionProps) {
  const { t } = useLocale();
  const [confirmState, setConfirmState] = useState<TransferConfirmState>('idle');
  const [isLoading, setIsLoading] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => whenMotionAllowed(() => {
    if (!containerRef.current) return;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        containerRef.current,
        { opacity: 0, y: 12 },
        { opacity: 1, y: 0, duration: 0.35, ease: E.quart },
      );
    });
    return () => ctx.revert();
  }), []);

  const actions = notification.notif_metadata?.actions ?? [];
  const approveAction = actions.find((a) => a.id === 'approve' || a.label.toLowerCase().includes('approve'));
  const rejectAction = actions.find((a) => a.id === 'reject' || a.label.toLowerCase().includes('reject'));

  const handleAction = useCallback(
    async (action: { url: string; method: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH'; label: string; payload?: Record<string, unknown> }) => {
      setIsLoading(true);
      try {
        await notificationApi.callAction(action.method, action.url, action.payload);
        toast.success(t('notifications.toast.actionSuccess', { label: action.label }));
        onActionComplete(notification.id);
      } catch {
        toast.error(t('notifications.toast.actionError', { label: action.label }));
      } finally {
        setIsLoading(false);
        setConfirmState('idle');
      }
    },
    [notification.id, onActionComplete, t],
  );

  const handleConfirm = useCallback(() => {
    if (confirmState === 'confirming_approve' && approveAction) {
      handleAction(approveAction);
    } else if (confirmState === 'confirming_reject' && rejectAction) {
      handleAction(rejectAction);
    }
  }, [confirmState, approveAction, rejectAction, handleAction]);

  if (!approveAction && !rejectAction) return null;

  const size = compact ? 'sm' : 'sm';

  return (
    <div ref={containerRef}>
      {confirmState === 'idle' ? (
        <TransferApprovalButtons
          t={t}
          size={size}
          hasApprove={!!approveAction}
          hasReject={!!rejectAction}
          isLoading={isLoading}
          onApprove={() => setConfirmState('confirming_approve')}
          onReject={() => setConfirmState('confirming_reject')}
        />
      ) : (
        <TransferApprovalConfirm
          t={t}
          size={size}
          confirmState={confirmState}
          isLoading={isLoading}
          onConfirm={handleConfirm}
          onCancel={() => setConfirmState('idle')}
        />
      )}
    </div>
  );
}
