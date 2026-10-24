import type { ComponentType } from 'react';
import type { NotificationResponse } from '@/components/notifications/types/notification';

export interface AnimationConfig {
  from: { opacity: number; y: number; scale?: number };
  to: { opacity: number; y: number; scale?: number };
  duration: number;
  ease: string;
  stagger?: number;
}

export interface NotificationActionProps {
  notification: NotificationResponse;
  onActionComplete: (notificationId: string) => void;
  compact?: boolean;
}

export interface NotificationActionHandler {
  readonly type: string;
  readonly component: ComponentType<NotificationActionProps>;
  shouldRender: (notification: NotificationResponse) => boolean;
  animationConfig?: AnimationConfig;
}
