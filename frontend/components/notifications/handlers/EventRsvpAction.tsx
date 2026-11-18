'use client';

import { useCallback, useState } from 'react';
import { Loader2, UserCheck, XCircle } from 'lucide-react';
import { toast } from 'sonner';
import { notificationApi } from '@/lib/api';
import { Button } from '@/components/members/ui/button';
import { useLocale } from '@/components/members/context/locale-context';
import type { NotificationActionProps } from '../types';
import type { NotificationAction } from '../types/notification';

/**
 * One-tap RSVP for an event notification.
 *
 * The endpoints come from `notif_metadata.actions` (the authenticated vote
 * routes), so the button acts with the reader's own session — a ghost never
 * receives these actions from the producer. Labels are localized here; the
 * stored label is only a fallback for surfaces without the events namespace.
 */
export function EventRsvpAction({
  notification,
  onActionComplete,
}: NotificationActionProps) {
  const { t } = useLocale();
  const [loadingAction, setLoadingAction] = useState<string | null>(null);

  const actions: NotificationAction[] = notification.notif_metadata?.actions ?? [];
  const joinAction = actions.find((action) => action.id === 'join');
  const declineAction = actions.find((action) => action.id === 'decline');

  const runAction = useCallback(
    async (action: NotificationAction) => {
      const label =
        action.id === 'join'
          ? t('events.vote.join')
          : t('events.vote.decline');
      setLoadingAction(action.id);
      try {
        await notificationApi.callAction(
          action.method,
          action.url,
          action.payload,
        );
        toast.success(t('notifications.toast.actionSuccess', { label }));
        onActionComplete(notification.id);
      } catch {
        toast.error(t('notifications.toast.actionError', { label }));
      } finally {
        setLoadingAction(null);
      }
    },
    [notification.id, onActionComplete, t],
  );

  if (!joinAction && !declineAction) return null;

  return (
    <div className="mt-2 flex flex-wrap gap-2">
      {joinAction ? (
        <Button
          size="sm"
          className="rounded-lg"
          disabled={loadingAction !== null}
          onClick={() => runAction(joinAction)}
        >
          {loadingAction === joinAction.id ? (
            <Loader2 className="mr-1 h-3 w-3 animate-spin" />
          ) : (
            <UserCheck className="mr-1 h-3 w-3" />
          )}
          {t('events.vote.join')}
        </Button>
      ) : null}
      {declineAction ? (
        <Button
          size="sm"
          variant="outline"
          className="rounded-lg"
          disabled={loadingAction !== null}
          onClick={() => runAction(declineAction)}
        >
          {loadingAction === declineAction.id ? (
            <Loader2 className="mr-1 h-3 w-3 animate-spin" />
          ) : (
            <XCircle className="mr-1 h-3 w-3" />
          )}
          {t('events.vote.decline')}
        </Button>
      ) : null}
    </div>
  );
}
