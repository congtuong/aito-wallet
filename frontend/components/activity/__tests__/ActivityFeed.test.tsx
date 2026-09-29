/**
 * Phase 09 — ActivityFeed component tests.
 *
 * Covers:
 * - Renders a list of entries
 * - Shows an empty state when no entries
 * - Calls the api.list with an event filter
 */
import { describe, test, expect, beforeEach, jest } from 'bun:test'

import { render, screen, waitFor } from '@testing-library/react'

jest.mock('next/link', () => {
  function MockLink({ children, href }: { children: React.ReactNode; href: string }) {
    return <a href={href}>{children}</a>
  }
  MockLink.displayName = 'MockLink'
  return MockLink
})

const mockList = jest.fn()

jest.mock('@/lib/api', () => ({
  activityApi: {
    list: (...args: unknown[]) => mockList(...args),
  },
}))

jest.mock('@/lib/locale-context', () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        'activity.title': 'Activity Log',
        'activity.empty': 'No activity yet.',
        'activity.loading': 'Loading…',
        'activity.filter.all': 'All events',
        'activity.filter.pin.changed': 'Pin changed',
        'activity.filter.pin.reset': 'Pin reset',
        'activity.filter.share_token.rotated': 'Share token rotated',
        'activity.filter.ghost.linked': 'Ghost linked',
        'activity.filter.member.archived': 'Member archived',
        'activity.filter.member.restored': 'Member restored',
        'activity.filter.member.merged': 'Member merged',
        'activity.filter.member.unmerged': 'Member unmerged',
        'activity.event.pin.changed': 'PIN changed',
        'activity.event.pin.reset': 'PIN reset',
        'activity.event.share_token.rotated': 'Share token rotated',
      }
      return dict[key] || key
    },
    locale: 'en',
  }),
}))

import { ActivityFeed } from '../ActivityFeed'
import type { ActivityLogResponse, PaginatedData } from '@/lib/types'

const baseEntry: ActivityLogResponse = {
  id: 'row-1',
  tenant_id: 'tenant-1',
  member_id: 'member-1',
  action: 'pin.changed',
  entity_type: 'member',
  entity_id: 'member-1',
  changes: { member_id: 'member-1' },
  created_at: '2026-09-29T12:00:00Z',
}

const paginated = (
  items: ActivityLogResponse[],
  total = items.length,
): PaginatedData<ActivityLogResponse> => ({
  items,
  total,
  page: 1,
  page_size: 20,
  pages: Math.max(1, Math.ceil(total / 20)),
})

describe('ActivityFeed', () => {
  beforeEach(() => {
    mockList.mockReset()
  })

  test('renders entries returned by the API', async () => {
    mockList.mockResolvedValueOnce(
      paginated([
        baseEntry,
        { ...baseEntry, id: 'row-2', action: 'pin.reset' },
      ]),
    )

    render(<ActivityFeed tenantId="tenant-1" />)

    await waitFor(() => {
      expect(mockList).toHaveBeenCalled()
    })

    expect(await screen.findByText('pin.changed')).toBeInTheDocument()
    expect(await screen.findByText('pin.reset')).toBeInTheDocument()
  })

  test('shows an empty state when there are no entries', async () => {
    mockList.mockResolvedValueOnce(paginated([]))

    render(<ActivityFeed tenantId="tenant-1" />)

    expect(
      await screen.findByText(/no activity/i),
    ).toBeInTheDocument()
  })

  test('passes an event filter to activityApi.list', async () => {
    mockList.mockResolvedValueOnce(paginated([baseEntry]))

    render(<ActivityFeed tenantId="tenant-1" eventFilter="pin.changed" />)

    await waitFor(() => {
      expect(mockList).toHaveBeenCalledWith(
        'tenant-1',
        expect.objectContaining({ event: 'pin.changed' }),
      )
    })
  })
})