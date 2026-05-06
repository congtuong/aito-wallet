'use client'

import { Button } from '@/components/ui/button'
import { useLocale } from '@/lib/locale-context'

const LOCALES = [
  { code: 'vi' as const, label: 'VI' },
  { code: 'en' as const, label: 'EN' },
]

export function LocaleToggle() {
  const { locale, setLocale } = useLocale()

  return (
    <div className="inline-flex items-center gap-1 rounded-xl border border-border/70 bg-background/80 p-1">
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
  )
}
