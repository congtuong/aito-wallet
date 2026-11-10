'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import gsap from 'gsap';
import { CheckCircle2, Loader2, XCircle } from 'lucide-react';
import { toast } from 'sonner';
import { notificationApi } from '@/lib/api';
import { Button } from '@/components/members/ui/button';
import { useLocale } from '@/components/members/context/locale-context';
import { whenMotionAllowed } from '@/components/motion/when-motion-allowed';
import { E } from '@/lib/motion/tokens';
import type { NotificationActionProps } from '../types';
import type { NotificationAction } from '../types/notification';

/**
 * Approve / reject buttons for a pending cash-out notification.
 *
 * The URL and method come from `notif_metadata.actions`; only the labels are
 * localized here. The buttons are hidden once the action has been sent, and
 * the notification list refreshes through `onActionComplete`.
 */
export function CashOutApprovalAction({
  notification,
  onActionComplete,
  compact,
}: NotificationActionProps) {
  const { t } = useLocale();
  const [loadingAction, setLoadingAction] = useState<string | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(
    () =>
      whenMotionAllowed(() => {
        if (!containerRef.current) return;
        const ctx = gsap.context(() => {
          gsap.fromTo(
            containerRef.current,
            { opacity: 0, y: 12 },
            { opacity: 1, y: 0, duration: 0.35, ease: E.quart },
          );
        });
        return () => ctx.revert();
      }),
    [],
  );

  const actions: NotificationAction[] = notification.notif_metadata?.actions ?? [];
  const approveAction = actions.find((action) => action.id === 'approve');
  const rejectAction = actions.find((action) => action.id === 'reject');

  const runAction = useCallback(
    async (action: NotificationAction) => {
      setLoadingAction(action.id);
      try {
        await notificationApi.callAction(
          action.method,
          action.url,
          action.payload,
        );
        toast.success(
          t('notifications.toast.actionSuccess', { label: action.label }),
        );
        onActionComplete(notification.id);
      } catch {
        toast.error(
          t('notifications.toast.actionError', { label: action.label }),
        );
      } finally {
        setLoadingAction(null);
      }
    },
    [notification.id, onActionComplete, t],
  );

  if (!approveAction && !rejectAction) return null;

  return (
    <div ref={containerRef} className="mt-2 flex flex-wrap gap-2">
      {approveAction ? (
        <Button
          size={compact ? 'sm' : 'sm'}
          className="rounded-lg"
          disabled={loadingAction !== null}
          onClick={() => runAction(approveAction)}
        >
          {loadingAction === approveAction.id ? (
            <Loader2 className="mr-1 h-3 w-3 animate-spin" />
          ) : (
            <CheckCircle2 className="mr-1 h-3 w-3" />
          )}
          {t('cashOut.detail.approval.approve')}
        </Button>
      ) : null}
      {rejectAction ? (
        <Button
          size="sm"
          variant="destructive"
          className="rounded-lg"
          disabled={loadingAction !== null}
          onClick={() => runAction(rejectAction)}
        >
          {loadingAction === rejectAction.id ? (
            <Loader2 className="mr-1 h-3 w-3 animate-spin" />
          ) : (
            <XCircle className="mr-1 h-3 w-3" />
          )}
          {t('cashOut.detail.approval.reject')}
        </Button>
      ) : null}
    </div>
  );
}
