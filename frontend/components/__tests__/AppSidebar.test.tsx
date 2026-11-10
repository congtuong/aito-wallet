import { render, screen } from '@testing-library/react';

// 1. Mocks must come before component imports in Bun
jest.mock('next/navigation', () => ({
  usePathname: () => '/t/tenant-1/dashboard',
}))

jest.mock('@/components/members/context/locale-context', () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dictionary: Record<string, string> = {
        'common.dashboard': 'Dashboard',
        'common.finance': 'Finance',
        'common.community': 'Community',
        'common.settings': 'Settings',
        'common.userGuide': 'User Guide',
        'app.nav.myGroups': 'My Groups',
        'app.nav.joinGroup': 'Join New Group',
        'app.nav.account': 'Account',
        'app.nav.profile': 'Profile Settings',
        'app.nav.signOut': 'Sign Out',
      }
      return dictionary[key] || key
    },
    locale: 'en',
  }),
}))

jest.mock('next/link', () => {
  // @ts-expect-error - React is global or provided by transformer
  function MockLink({ children, href }: { children: React.ReactNode; href: string }) {
    // @ts-expect-error - React is global
    return <a href={href}>{children}</a>
  }
  MockLink.displayName = 'MockLink'
  return MockLink
})

jest.mock('@/components/cash-out/context/auth', () => ({
  useAuth: () => ({
    user: { id: 'user-1', name: 'John Doe', email: 'john@example.com' },
  }),
}))

jest.mock('@/components/NotificationPopover', () => ({
  NotificationPopover: () => <div data-testid="notification-popover" />,
}))

// 2. Now import the component
import { AppSidebar } from '../AppSidebar'

describe('AppSidebar', () => {
  const mockTenant = { id: 'tenant-1', name: 'Badminton Club' }
  const mockUser = { id: 'user-1', name: 'John Doe', email: 'john@example.com' }

  it('renders core navigation items', () => {
    render(
      <AppSidebar
        tenantId="tenant-1"
        tenant={mockTenant}
        user={mockUser}
        isCollapsed={false}
        onToggleCollapse={() => {}}
      />
    )

    expect(screen.getByText('Dashboard')).toBeInTheDocument()
    expect(screen.getByText('Finance')).toBeInTheDocument()
    expect(screen.getByText('Community')).toBeInTheDocument()
    expect(screen.getByText('Settings')).toBeInTheDocument()
  })

  it('highlights the active item', () => {
    render(
      <AppSidebar
        tenantId="tenant-1"
        tenant={mockTenant}
        user={mockUser}
        isCollapsed={false}
        onToggleCollapse={() => {}}
      />
    )
    // The active state is exposed as a data attribute so the visual
    // treatment (soft primary tint) can evolve without breaking the test.
    expect(
      screen.getByText('Dashboard').closest('[data-nav-active]'),
    ).toHaveAttribute('data-nav-active', 'true')
  })
})
