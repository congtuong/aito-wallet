'use client'

import { createContext, useCallback, useContext, useEffect, useMemo, useState, useRef } from 'react'
import gsap from 'gsap'

import { EffectiveTheme, resolveEffectiveTheme, ThemeMode } from '@/lib/context/theme-mode'
import { E } from '@/lib/motion/tokens'

const THEME_STORAGE_KEY = 'courtpay.theme-mode'

interface ThemeContextValue {
  mode: ThemeMode
  theme: EffectiveTheme
  setMode: (mode: ThemeMode) => void
}

const ThemeContext = createContext<ThemeContextValue | null>(null)

function getInitialMode(): ThemeMode {
  if (typeof window === 'undefined') return 'system'
  const stored = window.localStorage.getItem(THEME_STORAGE_KEY)
  return stored === 'light' || stored === 'dark' || stored === 'system' ? stored : 'system'
}

function getSystemPrefersDark(): boolean {
  if (typeof window === 'undefined') return false
  return window.matchMedia('(prefers-color-scheme: dark)').matches
}

function applyThemeClass(theme: EffectiveTheme): void {
  if (typeof document === 'undefined') return
  document.documentElement.classList.toggle('dark', theme === 'dark')
}

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [mode, setModeState] = useState<ThemeMode>(getInitialMode)
  const [prefersDark, setPrefersDark] = useState<boolean>(getSystemPrefersDark)
  const overlayRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (typeof window === 'undefined') return
    const media = window.matchMedia('(prefers-color-scheme: dark)')
    const onChange = (event: MediaQueryListEvent) => setPrefersDark(event.matches)

    if (typeof media.addEventListener === 'function') {
      media.addEventListener('change', onChange)
      return () => media.removeEventListener('change', onChange)
    }

    media.addListener(onChange)
    return () => media.removeListener(onChange)
  }, [])

  const theme = useMemo(() => resolveEffectiveTheme(mode, prefersDark), [mode, prefersDark])

  const setMode = useCallback((nextMode: ThemeMode) => {
    if (nextMode === mode) return

    const nextTheme = resolveEffectiveTheme(nextMode, prefersDark)

    // If theme actually changes, do the animation
    if (nextTheme !== theme && typeof document !== 'undefined') {
      // Create a temporary flash/fade effect for premium feel
      const tl = gsap.timeline()

      // Simple flash to hide the jump
      tl.to(document.body, {
        opacity: 0.8,
        duration: 0.1,
        onComplete: () => {
          setModeState(nextMode)
          if (typeof window !== 'undefined') {
            window.localStorage.setItem(THEME_STORAGE_KEY, nextMode)
          }
        }
      })
      tl.to(document.body, {
        opacity: 1,
        duration: 0.4,
        ease: E.quart
      })
    } else {
      setModeState(nextMode)
      if (typeof window !== 'undefined') {
        window.localStorage.setItem(THEME_STORAGE_KEY, nextMode)
      }
    }
  }, [mode, theme, prefersDark])

  useEffect(() => {
    applyThemeClass(theme)
  }, [theme])

  const value = useMemo(() => ({ mode, theme, setMode }), [mode, theme, setMode])

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>
}

export function useTheme() {
  const context = useContext(ThemeContext)
  if (!context) {
    throw new Error('useTheme must be used within ThemeProvider')
  }
  return context
}
