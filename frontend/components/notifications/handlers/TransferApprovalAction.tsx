'use client';

import { useRef, useEffect, useState, useCallback } from 'react';
import gsap from 'gsap';
import { E } from '@/lib/motion/tokens';
import { Button } from '@/components/ui/button';
import { Loader2, CheckCircle2, XCircle } from 'lucide-react';
import { notificationApi } from '@/lib/api';
import { useLocale } from '@/lib/locale-context';
import { toast } from 'sonner';
import type { NotificationActionProps } from '../types';

type ConfirmState = 'idle' | 'confirming_approve' | 'confirming_reject';

export function TransferApprovalAction({ notification, onActionComplete, compact }: NotificationActionProps) {
  const { t } = useLocale();
  const [confirmState, setConfirmState] = useState<ConfirmState>('idle');
  const [isLoading, setIsLoading] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!containerRef.current) return;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        containerRef.current,
        { opacity: 0, y: 12 },
        { opacity: 1, y: 0, duration: 0.35, ease: E.quart },
      );
    });
    return () => ctx.revert();
  }, []);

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
        <div className="flex gap-2 mt-2">
          {approveAction && (
            <Button
              size={size}
              onClick={() => setConfirmState('confirming_approve')}
              disabled={isLoading}
            >
              <CheckCircle2 className="h-3.5 w-3.5 mr-1" />
              {t('notifications.actions.approve')}
            </Button>
          )}
          {rejectAction && (
            <Button
              size={size}
              variant="destructive"
              onClick={() => setConfirmState('confirming_reject')}
              disabled={isLoading}
            >
              <XCircle className="h-3.5 w-3.5 mr-1" />
              {t('notifications.actions.reject')}
            </Button>
          )}
        </div>
      ) : (
        <div className="mt-2 space-y-2">
          <p className="text-sm text-muted-foreground">
            {confirmState === 'confirming_approve'
              ? t('notifications.actions.confirmApprove')
              : t('notifications.actions.confirmReject')}
          </p>
          <div className="flex gap-2">
            <Button
              size={size}
              variant={confirmState === 'confirming_approve' ? 'default' : 'destructive'}
              onClick={handleConfirm}
              disabled={isLoading}
            >
              {isLoading ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 mr-1 animate-spin" />
                  {confirmState === 'confirming_approve'
                    ? t('notifications.actions.approving')
                    : t('notifications.actions.rejecting')}
                </>
              ) : (
                t('notifications.actions.confirm')
              )}
            </Button>
            <Button
              size={size}
              variant="outline"
              onClick={() => setConfirmState('idle')}
              disabled={isLoading}
            >
              {t('notifications.actions.cancel')}
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
