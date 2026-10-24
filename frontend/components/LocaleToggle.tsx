'use client'

import { Languages } from 'lucide-react'

import { Button } from '@/components/members/ui/button'
import { useLocale } from '@/components/members/context/locale-context'

const LOCALES = [
  { code: 'vi' as const, label: 'VI' },
  { code: 'en' as const, label: 'EN' },
]

interface LocaleToggleProps {
  isCollapsed?: boolean
}

export function LocaleToggle({ isCollapsed }: LocaleToggleProps) {
  const { locale, setLocale } = useLocale()

  if (isCollapsed) {
    const nextLocale = locale === 'vi' ? 'en' : 'vi'

    return (
      <Button
        type="button"
        size="icon"
        variant="ghost"
        className="h-9 w-9 rounded-xl"
        onClick={() => setLocale(nextLocale)}
        aria-label={`Language: ${locale.toUpperCase()}. Click to switch to ${nextLocale.toUpperCase()}`}
        title={locale.toUpperCase()}
      >
        <Languages className="h-4 w-4" />
      </Button>
    )
  }

  return (
    <>
      <div className="hidden sm:inline-flex items-center gap-1 rounded-xl border border-border/70 bg-background/80 p-1">
        {LOCALES.map(({ code, label }) => (
          <Button
            key={code}
            type="button"
            size="sm"
            variant={locale === code ? 'default' : 'ghost'}
            className="h-8 rounded-lg px-2 text-xs font-bold"
            onClick={() => setLocale(code)}
            aria-label={`Set locale ${label}`}
          >
            {label}
          </Button>
        ))}
      </div>
      <div className="sm:hidden">
        <Button
          type="button"
          size="icon"
          variant="ghost"
          className="h-9 w-9 rounded-xl border border-border/70 bg-background/80"
          onClick={() => setLocale(locale === 'vi' ? 'en' : 'vi')}
          aria-label={`Language: ${locale.toUpperCase()}. Click to switch to ${locale === 'vi' ? 'EN' : 'VI'}`}
          title={locale.toUpperCase()}
        >
          <Languages className="h-4 w-4" />
        </Button>
      </div>
    </>
  )
}
