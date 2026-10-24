'use client'

import { Moon, Sun, Monitor } from 'lucide-react'

import { Button } from '@/components/members/ui/button'
import { useTheme } from '@/lib/context/theme-context'
import { ThemeMode } from '@/lib/context/theme-mode'
import { cn } from '@/components/parts/helpers/utils'

const MODES: Array<{ mode: ThemeMode; icon: typeof Sun; label: string }> = [
  { mode: 'light', icon: Sun, label: 'Light' },
  { mode: 'dark', icon: Moon, label: 'Dark' },
  { mode: 'system', icon: Monitor, label: 'System' },
]

interface ThemeToggleProps {
  isCollapsed?: boolean
}

export function ThemeToggle({ isCollapsed }: ThemeToggleProps) {
  const { mode, setMode } = useTheme()

  if (isCollapsed) {
    const current = MODES.find(m => m.mode === mode) ?? MODES[2]
    const CurrentIcon = current.icon
    const nextIndex = (MODES.findIndex(m => m.mode === mode) + 1) % MODES.length

    return (
      <Button
        type="button"
        size="icon"
        variant="ghost"
        className="h-9 w-9 rounded-xl"
        onClick={() => setMode(MODES[nextIndex].mode)}
        aria-label={`Theme: ${current.label}. Click to switch to ${MODES[nextIndex].label}`}
        title={current.label}
      >
        <CurrentIcon className="h-4 w-4" />
      </Button>
    )
  }

  return (
    <>
      <div className="hidden sm:inline-flex items-center gap-1 rounded-xl border border-border/70 bg-background/80 p-1">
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
      <div className="sm:hidden">
        <Button
          type="button"
          size="icon"
          variant="ghost"
          className="h-9 w-9 rounded-xl border border-border/70 bg-background/80"
          onClick={() => setMode(MODES[(MODES.findIndex(m => m.mode === mode) + 1) % MODES.length].mode)}
          aria-label="Toggle theme"
        >
          {mode === 'light' ? <Sun className="h-4 w-4" /> : mode === 'dark' ? <Moon className="h-4 w-4" /> : <Monitor className="h-4 w-4" />}
        </Button>
      </div>
    </>
  )
}
