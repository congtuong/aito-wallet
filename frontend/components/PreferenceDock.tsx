'use client'

import { LocaleToggle } from '@/components/LocaleToggle'
import { ThemeToggle } from '@/components/ThemeToggle'

export function PreferenceDock() {
  return (
    <div className="inline-flex items-center gap-2 rounded-2xl border border-border/70 bg-background/80 p-2 backdrop-blur-sm">
      <LocaleToggle />
      <ThemeToggle />
    </div>
  )
}
