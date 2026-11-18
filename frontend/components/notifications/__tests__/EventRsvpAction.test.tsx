import { describe, test, expect, beforeEach, jest } from 'bun:test';

import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { EventRsvpAction } from '../handlers/EventRsvpAction';
import type { NotificationResponse } from '@/components/notifications/types/notification';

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
    t: (key: string, vars?: Record<string, string | number>) => {
      const dict: Record<string, string> = {
        'events.vote.join': 'Join',
        'events.vote.decline': 'Decline',
        'notifications.toast.actionSuccess': '{{label}} succeeded',
        'notifications.toast.actionError': 'Error: {{label}}',
      };
      let out = dict[key] || key;
      for (const [name, value] of Object.entries(vars ?? {})) {
        out = out.replace(`{{${name}}}`, String(value));
      }
      return out;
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
  type: 'event_created',
  title: 'New event: Sunday match',
  message: 'Host created Sunday match',
  is_read: false,
  created_at: '2026-01-01T00:00:00Z',
  notif_metadata: {
    event_id: 'event-1',
    actions: [
      {
        id: 'join',
        label: 'Tham gia',
        url: '/api/tenants/tenant-1/events/event-1/vote',
        method: 'POST' as const,
        variant: 'primary' as const,
        payload: { vote_kind: 'yes' },
      },
      {
        id: 'decline',
        label: 'Không tham gia',
        url: '/api/tenants/tenant-1/events/event-1/vote',
        method: 'POST' as const,
        variant: 'outline' as const,
        payload: { vote_kind: 'no' },
      },
    ],
  },
};

describe('EventRsvpAction', () => {
  beforeEach(() => {
    mockCallAction.mockClear();
    mockToastSuccess.mockClear();
    mockToastError.mockClear();
  });

  test('renders join and decline buttons', () => {
    render(
      <EventRsvpAction
        notification={notificationWithActions}
        onActionComplete={() => {}}
      />,
    );
    expect(screen.getByText('Join')).toBeTruthy();
    expect(screen.getByText('Decline')).toBeTruthy();
  });

  test('joins through the vote endpoint and reports completion', async () => {
    const onComplete = jest.fn();
    render(
      <EventRsvpAction
        notification={notificationWithActions}
        onActionComplete={onComplete}
      />,
    );

    fireEvent.click(screen.getByText('Join'));

    await waitFor(() => expect(mockCallAction).toHaveBeenCalledTimes(1));
    expect(mockCallAction).toHaveBeenCalledWith(
      'POST',
      '/api/tenants/tenant-1/events/event-1/vote',
      { vote_kind: 'yes' },
    );
    expect(mockToastSuccess).toHaveBeenCalledWith('Join succeeded');
    expect(onComplete).toHaveBeenCalledWith('notif-1');
  });

  test('renders nothing when the producer sent no actions (ghost member)', () => {
    const { container } = render(
      <EventRsvpAction
        notification={{ ...notificationWithActions, notif_metadata: {} }}
        onActionComplete={() => {}}
      />,
    );
    expect(container.textContent).toBe('');
  });
});
