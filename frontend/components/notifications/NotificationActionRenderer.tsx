'use client';

import { useRef, useEffect } from 'react';
import gsap from 'gsap';
import { whenMotionAllowed } from '@/components/motion/when-motion-allowed';
import { NotificationActionFactory } from './NotificationActionFactory';
import { E } from '@/lib/motion/tokens';
import type { NotificationActionProps } from './types';
import type { NotificationResponse } from '@/components/notifications/types/notification';
import { notificationApi } from '@/lib/api';
import { useLocale } from '@/components/members/context/locale-context';
import { toast } from 'sonner';
import { Button } from '@/components/members/ui/button';
import { Loader2 } from 'lucide-react';
import { useState, useCallback } from 'react';

interface NotificationActionRendererProps {
  notification: NotificationResponse;
  onActionComplete: (notificationId: string) => void;
  factory: NotificationActionFactory;
  compact?: boolean;
}

export function NotificationActionRenderer({
  notification,
  onActionComplete,
  factory,
  compact = false,
}: NotificationActionRendererProps) {
  const handler = factory.get(notification.type);

  // Use registered handler if available and shouldRender passes
  if (handler && handler.shouldRender(notification)) {
    const HandlerComponent = handler.component;
    return <HandlerComponent notification={notification} onActionComplete={onActionComplete} compact={compact} />;
  }

  // Legacy fallback: render action buttons from notif_metadata.actions
  const actions = notification.notif_metadata?.actions;
  if (!actions || actions.length === 0) {
    return null;
  }

  return (
    <LegacyActionButtons
      notification={notification}
      onActionComplete={onActionComplete}
    />
  );
}

function LegacyActionButtons({
  notification,
  onActionComplete,
}: {
  notification: NotificationResponse;
  onActionComplete: (notificationId: string) => void;
}) {
  const { t } = useLocale();
  const [loadingAction, setLoadingAction] = useState<string | null>(null);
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

  const handleAction = useCallback(
    async (action: { id: string; label: string; url: string; method: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH'; payload?: Record<string, unknown> }) => {
      setLoadingAction(action.id);
      try {
        await notificationApi.callAction(action.method, action.url, action.payload);
        toast.success(t('notifications.toast.actionSuccess', { label: action.label }));
        onActionComplete(notification.id);
      } catch {
        toast.error(t('notifications.toast.actionError', { label: action.label }));
      } finally {
        setLoadingAction(null);
      }
    },
    [notification.id, onActionComplete, t],
  );

  const actions = notification.notif_metadata?.actions ?? [];

  return (
    <div ref={containerRef} className="flex flex-wrap gap-2 mt-2">
      {actions.map((action) => {
        const isLoading = loadingAction === action.id;
        const variant = action.variant === 'destructive' ? 'destructive' : action.variant === 'default' ? 'default' : 'outline';
        return (
          <Button
            key={action.id}
            size="sm"
            variant={variant as 'default' | 'destructive' | 'outline'}
            onClick={() => handleAction(action)}
            disabled={loadingAction !== null}
          >
            {isLoading && <Loader2 className="h-3 w-3 mr-1 animate-spin" />}
            {action.label}
          </Button>
        );
      })}
    </div>
  );
}
