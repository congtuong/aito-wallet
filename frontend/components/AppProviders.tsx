'use client'

import { AuthProvider } from '@/components/cash-out/context/auth'
import { LocaleProvider } from '@/components/members/context/locale-context'
import { ThemeProvider } from '@/lib/context/theme-context'

export function AppProviders({ children }: { children: React.ReactNode }) {
  return (
    <ThemeProvider>
      <LocaleProvider>
        <AuthProvider>{children}</AuthProvider>
      </LocaleProvider>
    </ThemeProvider>
  )
}
