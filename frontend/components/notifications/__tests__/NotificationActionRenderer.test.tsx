import { describe, test, expect, beforeEach, jest } from 'bun:test';

jest.mock('gsap', () => {
  const gsapMock = {
    context: (fn: () => void) => {
      fn();
      return { revert: () => {} };
    },
    fromTo: jest.fn(),
    to: jest.fn(),
    from: jest.fn(),
  };

  return {
    __esModule: true,
    default: gsapMock,
    gsap: gsapMock,
  };
});

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { NotificationActionRenderer } from '../NotificationActionRenderer';
import { NotificationActionFactory } from '../NotificationActionFactory';
import type { NotificationActionHandler, NotificationActionProps } from '../types';
import type { NotificationResponse } from '@/lib/types';

jest.mock('@/lib/api', () => ({
  notificationApi: {
    callAction: jest.fn().mockResolvedValue({ success: true }),
    markReadGlobal: jest.fn().mockResolvedValue({ success: true }),
  },
}));

jest.mock('@/components/members/context/locale-context', () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        'notifications.toast.actionSuccess': 'Action completed',
        'notifications.toast.actionError': 'Action failed',
      };
      return dict[key] || key;
    },
    locale: 'en',
  }),
}));

jest.mock('sonner', () => ({
  toast: { success: jest.fn(), error: jest.fn() },
}));

const baseNotification: NotificationResponse = {
  id: 'notif-1',
  tenant_id: 'tenant-1',
  member_id: 'member-1',
  type: 'transfer_approval',
  title: 'Confirm transfer',
  message: 'John requests approval',
  is_read: false,
  created_at: '2026-01-01T00:00:00Z',
};

const notificationWithActions: NotificationResponse = {
  ...baseNotification,
  notif_metadata: {
    actions: [
      { id: 'approve', label: 'Approve', url: '/api/tenants/t1/payments/p1/approve', method: 'POST' as const, variant: 'primary' as const },
      { id: 'reject', label: 'Reject', url: '/api/tenants/t1/payments/p1/reject', method: 'POST' as const, variant: 'destructive' as const },
    ],
  },
};

describe('NotificationActionRenderer', () => {
  let factory: NotificationActionFactory;

  beforeEach(() => {
    factory = new NotificationActionFactory();
  });

  test('renders registered handler component', () => {
    const HandlerComponent = ({ notification }: NotificationActionProps) => (
      <div data-testid="custom-handler">{notification.title}</div>
    );
    factory.register({
      type: 'transfer_approval',
      component: HandlerComponent,
      shouldRender: () => true,
    });

    render(
      <NotificationActionRenderer
        notification={baseNotification}
        onActionComplete={() => {}}
        factory={factory}
      />,
    );

    expect(screen.getByTestId('custom-handler')).toBeTruthy();
    expect(screen.getByText('Confirm transfer')).toBeTruthy();
  });

  test('renders legacy action buttons when no handler registered', () => {
    render(
      <NotificationActionRenderer
        notification={notificationWithActions}
        onActionComplete={() => {}}
        factory={factory}
      />,
    );

    expect(screen.getByText('Approve')).toBeTruthy();
    expect(screen.getByText('Reject')).toBeTruthy();
  });

  test('renders nothing when no handler and no actions in metadata', () => {
    const { container } = render(
      <NotificationActionRenderer
        notification={baseNotification}
        onActionComplete={() => {}}
        factory={factory}
      />,
    );

    expect(container.innerHTML).toBe('');
  });

  test('skips handler when shouldRender returns false', () => {
    factory.register({
      type: 'transfer_approval',
      component: () => <div data-testid="handler">Handler</div>,
      shouldRender: () => false,
    });

    // Falls through to legacy since shouldRender is false
    render(
      <NotificationActionRenderer
        notification={notificationWithActions}
        onActionComplete={() => {}}
        factory={factory}
      />,
    );

    // Should show legacy buttons, not handler
    expect(screen.getByText('Approve')).toBeTruthy();
  });

  test('passes compact prop to handler', () => {
    const HandlerComponent = ({ compact }: NotificationActionProps) => (
      <div data-testid="handler">{compact ? 'compact' : 'full'}</div>
    );
    factory.register({
      type: 'transfer_approval',
      component: HandlerComponent,
      shouldRender: () => true,
    });

    render(
      <NotificationActionRenderer
        notification={baseNotification}
        onActionComplete={() => {}}
        factory={factory}
        compact={true}
      />,
    );

    expect(screen.getByText('compact')).toBeTruthy();
  });
});
