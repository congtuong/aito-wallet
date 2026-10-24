/**
 * TDD red-phase tests for LinkTelegramStep.
 *
 * Verifies the onboarding step:
 *  1. Fetches link token + bot_username via `telegramApi.getLinkToken`
 *  2. Renders a deep-link with `https://t.me/<bot>?start=<token>`
 *  3. Polls `telegramApi.getStatus` until `is_linked === true`, then fires `onLinked`
 *  4. Renders a skip affordance
 */
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { LinkTelegramStep } from '../LinkTelegramStep'

jest.mock('@/components/members/context/locale-context', () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        'settings.telegram.connect': 'Connect Telegram',
        'settings.telegram.linked': 'Linked',
        'settings.telegram.notLinked': 'Not linked',
        'settings.telegram.status': 'Status',
        'settings.telegram.howTitle': 'How it works',
        'settings.telegram.howBody': 'Click connect to open Telegram.',
        'settings.telegram.userId': 'Telegram User ID: {{id}}',
        'common.skip': 'Skip',
        'common.later': 'Later',
        'common.dashboard': 'Dashboard',
        'common.cancel': 'Cancel',
        'common.continue': 'Continue',
        'common.close': 'Close',
        'common.back': 'Back',
        'common.retry': 'Retry',
        'common.save': 'Save',
      }
      return dict[key] ?? key
    },
    locale: 'en',
  }),
}))

const mockGetLinkToken = jest.fn()
const mockGetStatus = jest.fn()

jest.mock('@/lib/api', () => ({
  telegramApi: {
    getLinkToken: (...args: unknown[]) => mockGetLinkToken(...args),
    getStatus: (...args: unknown[]) => mockGetStatus(...args),
  },
}))

describe('LinkTelegramStep', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    jest.useFakeTimers()
  })

  afterEach(() => {
    jest.useRealTimers()
  })

  it('builds deep-link and calls onLinked once status returns is_linked=true', async () => {
    mockGetLinkToken.mockResolvedValue({
      token: 'TOKEN_ABC',
      bot_username: 'courtpay_bot',
    })
    mockGetStatus.mockResolvedValue({
      is_linked: true,
      telegram_user_id: '111',
      telegram_chat_id: '111',
    })

    const onLinked = jest.fn()
    render(<LinkTelegramStep tenantId="tenant-1" onLinked={onLinked} />)

    const connectBtn = await screen.findByRole('button', { name: /connect telegram/i })
    fireEvent.click(connectBtn)

    await waitFor(() => {
      expect(mockGetLinkToken).toHaveBeenCalledWith('tenant-1')
    })
    await waitFor(() => {
      expect(onLinked).toHaveBeenCalled()
    })

    const link = await screen.findByRole('link')
    expect(link.getAttribute('href')).toBe('https://t.me/courtpay_bot?start=TOKEN_ABC')
  })

  it('renders skip button that fires onSkip without auto-linking', async () => {
    mockGetStatus.mockResolvedValue({ is_linked: false })

    const onSkip = jest.fn()
    render(<LinkTelegramStep tenantId="tenant-1" onSkip={onSkip} />)

    const skipBtn = await screen.findByRole('button', { name: /skip/i })
    fireEvent.click(skipBtn)

    expect(onSkip).toHaveBeenCalled()
  })

  it('shows the deep-link URL once getLinkToken resolves', async () => {
    mockGetLinkToken.mockResolvedValue({
      token: 'TOKEN_XYZ',
      bot_username: 'courtpay_bot',
    })
    mockGetStatus.mockResolvedValue({ is_linked: false })

    render(<LinkTelegramStep tenantId="tenant-1" />)

    // Trigger the token fetch by clicking the connect button.
    const connectBtn = await screen.findByRole('button', { name: /connect telegram/i })
    fireEvent.click(connectBtn)

    await waitFor(() => {
      expect(mockGetLinkToken).toHaveBeenCalledWith('tenant-1')
    })

    // The rendered link should match the deep-link format.
    const link = await screen.findByRole('link')
    expect(link.getAttribute('href')).toBe('https://t.me/courtpay_bot?start=TOKEN_XYZ')
  })
})
