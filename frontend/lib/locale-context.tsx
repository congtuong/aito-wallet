'use client'

import { createContext, useCallback, useContext, useEffect, useMemo, useState, useRef } from 'react'
import gsap from 'gsap'

import { AppLocale, createTranslator, isAppLocale } from '@/lib/i18n'
import { E } from '@/lib/motion/tokens'

const LOCALE_STORAGE_KEY = 'courtpay.locale'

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
  const [locale, setLocaleState] = useState<AppLocale>('vi')
  const [displayLocale, setDisplayLocale] = useState<AppLocale>(locale)
  const contentRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    // Match the server's first render, then restore the browser preference.
    const frame = requestAnimationFrame(() => {
      const initialLocale = getInitialLocale()
      setLocaleState(initialLocale)
      setDisplayLocale(initialLocale)
    })
    return () => cancelAnimationFrame(frame)
  }, [])

  const setLocale = useCallback((nextLocale: AppLocale) => {
    if (nextLocale === locale) return

    // GSAP Transition
    if (contentRef.current) {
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
