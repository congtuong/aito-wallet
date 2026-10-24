'use client'

import { createContext, useCallback, useContext, useEffect, useMemo, useState, useRef } from 'react'
import gsap from 'gsap'

import { AppLocale, createTranslator, isAppLocale } from '@/lib/i18n'
import { setMoneyLocale } from '@/lib/api/format'
// Import the easing leaf directly, not the `tokens` barrel: `tokens.ts`
// re-exports the durations and the GSAP presets, and pulling those in
// for two easing curves would put the whole motion module on this
// context's import path.
import { E } from '@/lib/motion/easings'

const LOCALE_STORAGE_KEY = 'courtpay.locale'
/** The locale the server renders. The client adopts the stored one after
 * hydration, so the first paint matches on both sides. */
const DEFAULT_LOCALE: AppLocale = 'vi'

interface LocaleContextValue {
  locale: AppLocale
  setLocale: (locale: AppLocale) => void
  t: (key: string, vars?: Record<string, string | number>) => string
}

const LocaleContext = createContext<LocaleContextValue | null>(null)

function getInitialLocale(): AppLocale {
  if (typeof window === 'undefined') return 'vi'
  const stored = window.localStorage.getItem(LOCALE_STORAGE_KEY)
  if (isAppLocale(stored)) return stored

  const browserLang = window.navigator.language?.toLowerCase() || ''
  return browserLang.startsWith('vi') ? 'vi' : 'en'
}

export function LocaleProvider({ children }: { children: React.ReactNode }) {
  // The server has no localStorage, so it always renders the default
  // locale. Reading the stored locale on the client's first render would
  // hand React markup that does not match the server's, and every text
  // node would be a hydration error. Start from the server's locale and
  // adopt the stored one once the client has mounted — the first paint
  // is identical on both sides.
  const [locale, setLocaleState] = useState<AppLocale>(DEFAULT_LOCALE)
  const [displayLocale, setDisplayLocale] = useState<AppLocale>(DEFAULT_LOCALE)
  const contentRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    // Match the server's first render, then restore the browser preference.
    // The state change is deferred to a frame so the first paint is the
    // server's markup and the update is not a cascading render.
    const frame = requestAnimationFrame(() => {
      const initialLocale = getInitialLocale()
      setLocaleState(initialLocale)
      setDisplayLocale(initialLocale)
    })
    return () => cancelAnimationFrame(frame)
  }, [])

  const setLocale = useCallback((nextLocale: AppLocale) => {
    if (nextLocale === locale) return

    // GSAP Transition. Under reduced motion the swap happens straight
    // away instead of fading out and back in.
    const prefersReducedMotion =
      typeof window !== 'undefined' &&
      typeof window.matchMedia === 'function' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches

    if (contentRef.current && !prefersReducedMotion) {
      gsap.to(contentRef.current, {
        opacity: 0,
        y: -10,
        duration: 0.2,
        ease: E.quint,
        onComplete: () => {
          setLocaleState(nextLocale)
          setDisplayLocale(nextLocale)
          if (typeof window !== 'undefined') {
            window.localStorage.setItem(LOCALE_STORAGE_KEY, nextLocale)
          }
          gsap.to(contentRef.current, {
            opacity: 1,
            y: 0,
            duration: 0.3,
            ease: E.quart,
            delay: 0.1
          })
        }
      })
    } else {
      setLocaleState(nextLocale)
      setDisplayLocale(nextLocale)
      if (typeof window !== 'undefined') {
        window.localStorage.setItem(LOCALE_STORAGE_KEY, nextLocale)
      }
    }
  }, [locale])

  useEffect(() => {
    if (typeof document !== 'undefined') {
      document.documentElement.lang = locale
    }
    // Money is formatted outside React in most places, so the formatter
    // reads the locale from a module-level variable the provider keeps
    // in sync.
    setMoneyLocale(locale)
  }, [locale])

  const t = useMemo(() => createTranslator(displayLocale), [displayLocale])

  const value = useMemo(
    () => ({ locale: displayLocale, setLocale, t }),
    [displayLocale, setLocale, t],
  )

  return (
    <LocaleContext.Provider value={value}>
      <div ref={contentRef} className="contents">
        {children}
      </div>
    </LocaleContext.Provider>
  )
}

export function useLocale() {
  const context = useContext(LocaleContext)
  if (!context) {
    throw new Error('useLocale must be used within LocaleProvider')
  }
  return context
}
