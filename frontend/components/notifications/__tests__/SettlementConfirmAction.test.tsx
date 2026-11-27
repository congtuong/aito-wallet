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
import { SettlementConfirmAction } from '../handlers/SettlementConfirmAction';
import type { NotificationResponse } from '@/lib/types';

const mockSettlementGet = jest.fn();
const mockSettlementConfirm = jest.fn();
const mockToastSuccess = jest.fn();
const mockToastError = jest.fn();

jest.mock('@/lib/api', () => ({
  settlementApi: {
    get: (...args: unknown[]) => mockSettlementGet(...args),
    confirm: (...args: unknown[]) => mockSettlementConfirm(...args),
  },
  formatVnd: (amount: number) => new Intl.NumberFormat('vi-VN').format(amount) + ' ₫',
}));

jest.mock('@/components/members/context/locale-context', () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        'notifications.actions.settlement.title': 'Settlement Request',
        'notifications.actions.settlement.amount': 'Amount',
        'notifications.actions.settlement.from': 'From',
        'notifications.actions.settlement.transfers': 'transfers',
        'notifications.actions.settlement.confirmPayment': 'Confirm Payment',
        'notifications.actions.settlement.partialPayment': 'Partial Payment',
        'notifications.actions.settlement.paidAmount': 'Paid amount',
        'notifications.actions.settlement.confirming': 'Confirming...',
        'notifications.actions.settlement.confirmed': 'Confirmed!',
        'notifications.actions.settlement.alreadyPaid': 'Already paid',
        'notifications.actions.settlement.loading': 'Loading...',
        'notifications.toast.actionSuccess': 'Action completed',
        'notifications.toast.actionError': 'Action failed',
        'common.confirm': 'Confirm',
        'common.cancel': 'Cancel',
      };
      return dict[key] || key;
    },
    locale: 'en',
  }),
}));

jest.mock('sonner', () => ({
  toast: { success: mockToastSuccess, error: mockToastError },
}));

const baseNotification: NotificationResponse = {
  id: 'notif-2',
  tenant_id: 'tenant-1',
  member_id: 'member-1',
  type: 'settlement_created',
  title: 'Settlement request',
  message: 'John wants to settle 50000 VND',
  is_read: false,
  created_at: '2026-01-01T00:00:00Z',
  notif_metadata: { batch_id: 'batch-123' },
};

const mockBatchResponse = {
  batch: {
    id: 'batch-123',
    tenant_id: 'tenant-1',
    from_member_id: 'member-2',
    to_member_id: 'member-1',
    total_amount: 50000,
    paid_amount: 0,
    remaining_amount: 50000,
    transfer_count: 2,
    status: 'pending',
    from_member_name: 'John',
    to_member_name: 'Me',
  },
  qr_payload: null,
  bank_details: null,
};

describe('SettlementConfirmAction', () => {
  beforeEach(() => {
    mockSettlementGet.mockResolvedValue(mockBatchResponse);
    mockSettlementConfirm.mockResolvedValue({ success: true });
    mockToastSuccess.mockClear();
    mockToastError.mockClear();
  });

  test('fetches batch details on mount', async () => {
    render(
      <SettlementConfirmAction
        notification={baseNotification}
        onActionComplete={() => {}}
      />,
    );
    await waitFor(() => {
      expect(mockSettlementGet).toHaveBeenCalledWith('tenant-1', 'batch-123');
    });
  });

  test('renders batch details after fetch', async () => {
    await act(async () => {
      render(
        <SettlementConfirmAction
          notification={baseNotification}
          onActionComplete={() => {}}
        />,
      );
    });
    await waitFor(() => {
      expect(screen.getByText('John')).toBeTruthy();
      expect(screen.getByText(/50\.000/)).toBeTruthy();
    }, { timeout: 5000 });
  });

  test('confirms full payment on button click', async () => {
    const onComplete = jest.fn();
    render(
      <SettlementConfirmAction
        notification={baseNotification}
        onActionComplete={onComplete}
      />,
    );
    await waitFor(() => screen.getByText('Confirm Payment'));
    await act(async () => {
      fireEvent.click(screen.getByText('Confirm Payment'));
    });
    await waitFor(() => {
      expect(mockSettlementConfirm).toHaveBeenCalledWith(
        'tenant-1',
        'batch-123',
        50000,
        'notif-2',
        expect.any(String),
      );
      expect(onComplete).toHaveBeenCalledWith('notif-2');
    });
  });

  test('shows loading state during fetch', () => {
    mockSettlementGet.mockReturnValue(new Promise(() => {}));
    render(
      <SettlementConfirmAction
        notification={baseNotification}
        onActionComplete={() => {}}
      />,
    );
    expect(screen.getByText('Loading...')).toBeTruthy();
  });

  test('renders nothing when batch_id missing from metadata', () => {
    const noMeta: NotificationResponse = {
      ...baseNotification,
      notif_metadata: null,
    };
    const { container } = render(
      <SettlementConfirmAction
        notification={noMeta}
        onActionComplete={() => {}}
      />,
    );
    expect(container.innerHTML).toBe('');
  });

  test('shows error toast on confirm failure', async () => {
    mockSettlementConfirm.mockRejectedValue(new Error('Failed'));
    render(
      <SettlementConfirmAction
        notification={baseNotification}
        onActionComplete={() => {}}
      />,
    );
    await waitFor(() => screen.getByText('Confirm Payment'));
    await act(async () => {
      fireEvent.click(screen.getByText('Confirm Payment'));
    });
    await waitFor(() => {
      expect(mockToastError).toHaveBeenCalled();
    });
  });

  test('shows already paid when batch status is paid', async () => {
    mockSettlementGet.mockResolvedValue({
      ...mockBatchResponse,
      batch: { ...mockBatchResponse.batch, status: 'paid', paid_amount: 50000, remaining_amount: 0 },
    });
    render(
      <SettlementConfirmAction
        notification={baseNotification}
        onActionComplete={() => {}}
      />,
    );
    await waitFor(() => {
      expect(screen.getByText('Already paid')).toBeTruthy();
    });
  });

  test('renders in compact mode', async () => {
    render(
      <SettlementConfirmAction
        notification={baseNotification}
        onActionComplete={() => {}}
        compact={true}
      />,
    );
    await waitFor(() => {
      expect(screen.getByText('Confirm Payment')).toBeTruthy();
    });
  });
});
