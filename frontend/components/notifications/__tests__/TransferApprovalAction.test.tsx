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

import { render, screen, waitFor, fireEvent, act } from '@testing-library/react';
import { TransferApprovalAction } from '../handlers/TransferApprovalAction';
import type { NotificationResponse } from '@/lib/types';

const mockCallAction = jest.fn().mockResolvedValue({ success: true });
const mockToastSuccess = jest.fn();
const mockToastError = jest.fn();

jest.mock('@/lib/api', () => ({
  notificationApi: {
    callAction: (...args: unknown[]) => mockCallAction(...args),
  },
}));

jest.mock('@/components/members/context/locale-context', () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        'notifications.actions.approve': 'Approve',
        'notifications.actions.reject': 'Reject',
        'notifications.actions.confirm': 'Confirm',
        'notifications.actions.cancel': 'Cancel',
        'notifications.actions.confirmApprove': 'Confirm approval?',
        'notifications.actions.confirmReject': 'Confirm rejection?',
        'notifications.actions.approving': 'Approving...',
        'notifications.actions.rejecting': 'Rejecting...',
        'notifications.toast.actionSuccess': 'Action completed',
        'notifications.toast.actionError': 'Action failed',
      };
      return dict[key] || key;
    },
    locale: 'en',
  }),
}));

jest.mock('sonner', () => ({
  toast: { success: mockToastSuccess, error: mockToastError },
}));

const notificationWithActions: NotificationResponse = {
  id: 'notif-1',
  tenant_id: 'tenant-1',
  member_id: 'member-1',
  type: 'transfer_approval',
  title: 'Confirm transfer',
  message: 'John requests 50000 VND',
  is_read: false,
  created_at: '2026-01-01T00:00:00Z',
  notif_metadata: {
    actions: [
      { id: 'approve', label: 'Approve', url: '/api/tenants/t1/payments/p1/approve', method: 'POST' as const, variant: 'primary' as const },
      { id: 'reject', label: 'Reject', url: '/api/tenants/t1/payments/p1/reject', method: 'POST' as const, variant: 'destructive' as const },
    ],
  },
};

describe('TransferApprovalAction', () => {
  beforeEach(() => {
    mockCallAction.mockResolvedValue({ success: true });
  });

  test('renders approve and reject buttons', () => {
    render(
      <TransferApprovalAction
        notification={notificationWithActions}
        onActionComplete={() => {}}
      />,
    );
    expect(screen.getByText('Approve')).toBeTruthy();
    expect(screen.getByText('Reject')).toBeTruthy();
  });

  test('shows confirmation before approving', () => {
    render(
      <TransferApprovalAction
        notification={notificationWithActions}
        onActionComplete={() => {}}
      />,
    );
    fireEvent.click(screen.getByText('Approve'));
    expect(screen.getByText('Confirm approval?')).toBeTruthy();
  });

  test('calls API and onActionComplete on approve confirm', async () => {
    const onComplete = jest.fn();
    render(
      <TransferApprovalAction
        notification={notificationWithActions}
        onActionComplete={onComplete}
      />,
    );
    fireEvent.click(screen.getByText('Approve'));
    fireEvent.click(screen.getByText('Confirm'));
    await waitFor(() => {
      expect(mockCallAction).toHaveBeenCalledWith('POST', '/api/tenants/t1/payments/p1/approve', undefined);
      expect(onComplete).toHaveBeenCalledWith('notif-1');
    });
  });

  test('calls API on reject confirm', async () => {
    const onComplete = jest.fn();
    render(
      <TransferApprovalAction
        notification={notificationWithActions}
        onActionComplete={onComplete}
      />,
    );
    fireEvent.click(screen.getByText('Reject'));
    fireEvent.click(screen.getByText('Confirm'));
    await waitFor(() => {
      expect(mockCallAction).toHaveBeenCalledWith('POST', '/api/tenants/t1/payments/p1/reject', undefined);
      expect(onComplete).toHaveBeenCalledWith('notif-1');
    });
  });

  test('shows loading state during action', async () => {
    let resolveAction: (v: unknown) => void;
    mockCallAction.mockReturnValue(new Promise((resolve) => { resolveAction = resolve; }));
    render(
      <TransferApprovalAction
        notification={notificationWithActions}
        onActionComplete={() => {}}
      />,
    );
    fireEvent.click(screen.getByText('Approve'));
    fireEvent.click(screen.getByText('Confirm'));
    expect(screen.getByText('Approving...')).toBeTruthy();
    resolveAction!({ success: true });
  });

  test('shows error toast on API failure', async () => {
    mockCallAction.mockRejectedValue(new Error('Failed'));
    render(
      <TransferApprovalAction
        notification={notificationWithActions}
        onActionComplete={() => {}}
      />,
    );
    await act(async () => {
      fireEvent.click(screen.getByText('Approve'));
    });
    await act(async () => {
      fireEvent.click(screen.getByText('Confirm'));
    });
    await waitFor(() => {
      expect(mockToastError).toHaveBeenCalled();
    });
  });

  test('renders in compact mode', () => {
    render(
      <TransferApprovalAction
        notification={notificationWithActions}
        onActionComplete={() => {}}
        compact={true}
      />,
    );
    expect(screen.getByText('Approve')).toBeTruthy();
    expect(screen.getByText('Reject')).toBeTruthy();
  });
});
