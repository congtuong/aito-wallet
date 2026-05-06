'use client'

import { Moon, Sun, Monitor } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { useTheme } from '@/lib/theme-context'
import { ThemeMode } from '@/lib/theme-mode'

const MODES: Array<{ mode: ThemeMode; icon: typeof Sun; label: string }> = [
  { mode: 'light', icon: Sun, label: 'Light' },
  { mode: 'dark', icon: Moon, label: 'Dark' },
  { mode: 'system', icon: Monitor, label: 'System' },
]

export function ThemeToggle() {
  const { mode, setMode } = useTheme()

  return (
    <div className="inline-flex items-center gap-1 rounded-xl border border-border/70 bg-background/80 p-1">
      {MODES.map(({ mode: optionMode, icon: Icon, label }) => (
        <Button
          key={optionMode}
          type="button"
          size="icon"
          variant={mode === optionMode ? 'default' : 'ghost'}
          className="h-8 w-8 rounded-lg"
          onClick={() => setMode(optionMode)}
          aria-label={`Set theme ${label}`}
          title={label}
        >
          <Icon className="h-4 w-4" />
        </Button>
      ))}
    </div>
  )
}
