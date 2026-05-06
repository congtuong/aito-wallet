/** @jest-environment jsdom */
import { render, screen } from '@testing-library/react'
import { AppSidebar } from '../AppSidebar'

// Mock next/navigation
jest.mock('next/navigation', () => ({
  usePathname: () => '/t/tenant-1',
}))

jest.mock('@/lib/locale-context', () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dictionary: Record<string, string> = {
        'common.dashboard': 'Dashboard',
        'common.finance': 'Finance',
        'common.debts': 'Debts',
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
  }),
}))

// Mock next/link
jest.mock('next/link', () => {
  function MockLink({ children, href }: { children: React.ReactNode; href: string }) {
    return <a href={href}>{children}</a>
  }
  MockLink.displayName = 'MockLink'
  return MockLink
})

describe('AppSidebar', () => {
  const mockTenant = { id: 'tenant-1', name: 'Badminton Club' }
  const mockUser = { id: 'user-1', name: 'John Doe', email: 'john@example.com' }

  it('renders core navigation items', () => {
    render(<AppSidebar tenantId="tenant-1" tenant={mockTenant} user={mockUser} />)

    expect(screen.getByText('Dashboard')).toBeInTheDocument()
    expect(screen.getByText('Finance')).toBeInTheDocument()
    expect(screen.getByText('Community')).toBeInTheDocument()
    expect(screen.getByText('Settings')).toBeInTheDocument()
  })

  it('highlights the active item', () => {
    render(<AppSidebar tenantId="tenant-1" tenant={mockTenant} user={mockUser} />)
    const dashboardLink = screen.getByText('Dashboard').closest('button')
    // Check for active styles in the new premium design
    expect(dashboardLink).toHaveClass('bg-primary')
  })
})
