'use client'

import { AuthProvider } from '@/lib/auth'
import { LocaleProvider } from '@/lib/locale-context'
import { ThemeProvider } from '@/lib/theme-context'

export function AppProviders({ children }: { children: React.ReactNode }) {
  return (
    <ThemeProvider>
      <LocaleProvider>
        <AuthProvider>{children}</AuthProvider>
      </LocaleProvider>
    </ThemeProvider>
  )
}
