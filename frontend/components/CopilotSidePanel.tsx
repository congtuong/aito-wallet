'use client'

import { useEffect, useMemo, useRef, useState } from 'react'
import gsap from 'gsap'
import { ChevronRight, History, MessageSquareText, PanelRightClose, PanelRightOpen, Sparkles } from 'lucide-react'
import { CopilotChat } from '@/components/CopilotChat'
import { CopilotSessionManager } from '@/components/CopilotSessionManager'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/lib/auth'
import { usePrefersReducedMotion } from '@/lib/hooks/use-prefers-reduced-motion'
import {
  getInitialCopilotPanelOpen,
  persistCopilotPanelOpen,
} from '@/lib/copilot-panel'

interface CopilotSidePanelProps {
  tenantId?: string
}

export function CopilotSidePanel({ tenantId }: CopilotSidePanelProps) {
  const { user } = useAuth()
  const reduced = usePrefersReducedMotion()
  const [isOpen, setIsOpen] = useState(getInitialCopilotPanelOpen)
  const [isMobileOpen, setIsMobileOpen] = useState(false)
  const [showHistory, setShowHistory] = useState(false)
  const desktopPanelRef = useRef<HTMLDivElement | null>(null)
  const desktopContentRef = useRef<HTMLDivElement | null>(null)
  const desktopHeaderIconRef = useRef<HTMLDivElement | null>(null)
  const desktopHeaderHaloRef = useRef<HTMLSpanElement | null>(null)
  const desktopHeaderToggleRef = useRef<HTMLButtonElement | null>(null)
  const desktopHeaderToggleHaloRef = useRef<HTMLSpanElement | null>(null)
  const desktopCollapsedButtonRef = useRef<HTMLButtonElement | null>(null)
  const desktopCollapsedHaloRef = useRef<HTMLSpanElement | null>(null)
  const mobilePanelRef = useRef<HTMLDivElement | null>(null)
  const mobileBackdropRef = useRef<HTMLDivElement | null>(null)
  const mobileTriggerRef = useRef<HTMLButtonElement | null>(null)
  const mobileTriggerHaloRef = useRef<HTMLSpanElement | null>(null)

  useEffect(() => {
    persistCopilotPanelOpen(isOpen)
  }, [isOpen])

  useEffect(() => {
    const handleOpen = () => {
      setIsOpen(true)
      setIsMobileOpen(true)
    }

    window.addEventListener('copilot-panel-open', handleOpen)
    return () => window.removeEventListener('copilot-panel-open', handleOpen)
  }, [])

  useEffect(() => {
    if (!desktopPanelRef.current) {
      return
    }

    gsap.to(desktopPanelRef.current, {
      width: isOpen ? 420 : 76,
      duration: 0.35,
      ease: 'power3.out',
      overwrite: 'auto',
    })

    if (!desktopContentRef.current) {
      return
    }

    if (isOpen) {
      gsap.fromTo(
        desktopContentRef.current,
        { opacity: 0, x: 20 },
        { opacity: 1, x: 0, duration: 0.28, ease: 'power2.out', delay: 0.08, overwrite: 'auto' },
      )
    } else {
      gsap.to(desktopContentRef.current, {
        opacity: 0,
        x: 12,
        duration: 0.18,
        ease: 'power2.in',
        overwrite: 'auto',
      })
    }
  }, [isOpen])

  useEffect(() => {
    if (!mobilePanelRef.current || !mobileBackdropRef.current) {
      return
    }

    if (isMobileOpen) {
      gsap.set(mobileBackdropRef.current, { pointerEvents: 'auto' })
      gsap.to(mobileBackdropRef.current, {
        opacity: 1,
        duration: 0.25,
        ease: 'power2.out',
        overwrite: 'auto',
      })
      gsap.to(mobilePanelRef.current, {
        xPercent: 0,
        opacity: 1,
        duration: 0.45,
        ease: 'power3.out',
        overwrite: 'auto',
      })
    } else {
      gsap.to(mobileBackdropRef.current, {
        opacity: 0,
        duration: 0.22,
        ease: 'power2.in',
        overwrite: 'auto',
        onComplete: () => {
          if (mobileBackdropRef.current) {
            gsap.set(mobileBackdropRef.current, { pointerEvents: 'none' })
          }
        },
      })
      gsap.to(mobilePanelRef.current, {
        xPercent: 100,
        opacity: 0.85,
        duration: 0.25,
        ease: 'power2.in',
        overwrite: 'auto',
      })
    }
  }, [isMobileOpen])

  useEffect(() => {
    if (!desktopHeaderIconRef.current || !desktopHeaderHaloRef.current) {
      return
    }

    const icon = desktopHeaderIconRef.current
    const halo = desktopHeaderHaloRef.current

    // Skip the idle pulse when the user prefers reduced motion — an infinite
    // yoyo tween keeps the compositor busy even when nothing is happening.
    const idleTween = reduced
      ? null
      : gsap.to(halo, {
          scale: 1.06,
          opacity: 0.9,
          duration: 1.8,
          repeat: -1,
          yoyo: true,
          ease: 'sine.inOut',
        })

    const handleEnter = () => {
      gsap.to(icon, {
        y: -2,
        scale: 1.04,
        duration: 0.22,
        ease: 'power2.out',
        overwrite: 'auto',
      })
      gsap.to(halo, {
        scale: 1.12,
        opacity: 1,
        duration: 0.22,
        ease: 'power2.out',
        overwrite: 'auto',
      })
    }

    const handleLeave = () => {
      gsap.to(icon, {
        y: 0,
        scale: 1,
        duration: 0.22,
        ease: 'power2.out',
        overwrite: 'auto',
      })
    }

    icon.addEventListener('mouseenter', handleEnter)
    icon.addEventListener('mouseleave', handleLeave)

    return () => {
      idleTween?.kill()
      icon.removeEventListener('mouseenter', handleEnter)
      icon.removeEventListener('mouseleave', handleLeave)
    }
  }, [reduced])

  useEffect(() => {
    if (!desktopHeaderToggleRef.current || !desktopHeaderToggleHaloRef.current) {
      return
    }

    const trigger = desktopHeaderToggleRef.current
    const halo = desktopHeaderToggleHaloRef.current

    const handleEnter = () => {
      gsap.to(trigger, {
        y: -2,
        scale: 1.04,
        duration: 0.22,
        ease: 'power2.out',
        overwrite: 'auto',
      })
      gsap.to(halo, {
        scale: 1.08,
        opacity: 0.95,
        duration: 0.22,
        ease: 'power2.out',
        overwrite: 'auto',
      })
    }

    const handleLeave = () => {
      gsap.to(trigger, {
        y: 0,
        scale: 1,
        duration: 0.22,
        ease: 'power2.out',
        overwrite: 'auto',
      })
      gsap.to(halo, {
        scale: 1,
        opacity: 0.8,
        duration: 0.22,
        ease: 'power2.out',
        overwrite: 'auto',
      })
    }

    trigger.addEventListener('mouseenter', handleEnter)
    trigger.addEventListener('mouseleave', handleLeave)
    trigger.addEventListener('focus', handleEnter)
    trigger.addEventListener('blur', handleLeave)

    return () => {
      trigger.removeEventListener('mouseenter', handleEnter)
      trigger.removeEventListener('mouseleave', handleLeave)
      trigger.removeEventListener('focus', handleEnter)
      trigger.removeEventListener('blur', handleLeave)
    }
  }, [])

  useEffect(() => {
    if (!mobileTriggerRef.current || !mobileTriggerHaloRef.current) {
      return
    }

    const trigger = mobileTriggerRef.current
    const halo = mobileTriggerHaloRef.current

    const handleEnter = () => {
      gsap.to(trigger, {
        y: -3,
        scale: 1.04,
        duration: 0.22,
        ease: 'power2.out',
        overwrite: 'auto',
      })
      gsap.to(halo, {
        scale: 1.08,
        opacity: 0.95,
        duration: 0.22,
        ease: 'power2.out',
        overwrite: 'auto',
      })
    }

    const handleLeave = () => {
      gsap.to(trigger, {
        y: 0,
        scale: 1,
        duration: 0.22,
        ease: 'power2.out',
        overwrite: 'auto',
      })
      gsap.to(halo, {
        scale: 1,
        opacity: 0.8,
        duration: 0.22,
        ease: 'power2.out',
        overwrite: 'auto',
      })
    }

    trigger.addEventListener('mouseenter', handleEnter)
    trigger.addEventListener('mouseleave', handleLeave)
    trigger.addEventListener('focus', handleEnter)
    trigger.addEventListener('blur', handleLeave)

    return () => {
      trigger.removeEventListener('mouseenter', handleEnter)
      trigger.removeEventListener('mouseleave', handleLeave)
      trigger.removeEventListener('focus', handleEnter)
      trigger.removeEventListener('blur', handleLeave)
    }
  }, [])

  useEffect(() => {
    if (!desktopCollapsedButtonRef.current || !desktopCollapsedHaloRef.current) {
      return
    }

    const trigger = desktopCollapsedButtonRef.current
    const halo = desktopCollapsedHaloRef.current

    const handleEnter = () => {
      gsap.to(trigger, {
        y: -2,
        scale: 1.05,
        duration: 0.22,
        ease: 'power2.out',
        overwrite: 'auto',
      })
      gsap.to(halo, {
        scale: 1.1,
        opacity: 0.95,
        duration: 0.22,
        ease: 'power2.out',
        overwrite: 'auto',
      })
    }

    const handleLeave = () => {
      gsap.to(trigger, {
        y: 0,
        scale: 1,
        duration: 0.22,
        ease: 'power2.out',
        overwrite: 'auto',
      })
      gsap.to(halo, {
        scale: 1,
        opacity: 0.8,
        duration: 0.22,
        ease: 'power2.out',
        overwrite: 'auto',
      })
    }

    trigger.addEventListener('mouseenter', handleEnter)
    trigger.addEventListener('mouseleave', handleLeave)
    trigger.addEventListener('focus', handleEnter)
    trigger.addEventListener('blur', handleLeave)

    return () => {
      trigger.removeEventListener('mouseenter', handleEnter)
      trigger.removeEventListener('mouseleave', handleLeave)
      trigger.removeEventListener('focus', handleEnter)
      trigger.removeEventListener('blur', handleLeave)
    }
  }, [])

  const subtitle = useMemo(() => {
    if (user?.name) {
      return `Assisting ${user.name} in current tenant`
    }

    return 'AI Assistant for expenses, transfers, and reports'
  }, [user?.name])

  return (
    <>
      <div className="hidden xl:flex">
        <aside
          ref={desktopPanelRef}
          className="relative flex h-screen shrink-0 flex-col border-l border-border/70 bg-[linear-gradient(180deg,rgba(248,250,252,0.92),rgba(241,245,249,0.8))] shadow-[-30px_0_80px_-65px_rgba(15,23,42,0.75)] backdrop-blur-md dark:bg-[linear-gradient(180deg,rgba(15,23,42,0.96),rgba(15,23,42,0.88))]"
          style={{ width: 420 }}
        >
          <div className="flex items-center justify-between border-b border-border/70 px-4 py-4">
            <div className={`min-w-0 transition-opacity duration-200 ${isOpen ? 'opacity-100' : 'opacity-0'}`}>
              <div className="flex items-center gap-4">
                <div className="relative">
                  <span
                    ref={desktopHeaderHaloRef}
                    aria-hidden="true"
                    className="absolute inset-0 rounded-full bg-primary/15 ring-8 ring-primary/10 shadow-[0_18px_50px_-30px_rgba(14,165,233,0.65)]"
                  />
                  <div
                    ref={desktopHeaderIconRef}
                    className="relative flex h-10 w-10 items-center justify-center rounded-full border border-primary/20 bg-background/95 text-primary shadow-lg backdrop-blur"
                  >
                    <Sparkles className="h-4 w-4" />
                  </div>
                </div>
                <div>
                  <p className="text-sm font-semibold">Copilot</p>
                  <p className="text-xs text-muted-foreground">{subtitle}</p>
                </div>
              </div>
            </div>

            <div className="flex items-center gap-2 relative shrink-0">
              {isOpen && (
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  onClick={() => setShowHistory((prev) => !prev)}
                  className={`h-11 w-11 rounded-full border border-primary/20 bg-background/95 shadow-lg backdrop-blur transition-colors ${
                    showHistory ? 'text-primary bg-primary/10' : 'text-muted-foreground'
                  }`}
                  title={showHistory ? 'Back to Chat' : 'Chat History'}
                >
                  {showHistory ? <MessageSquareText className="h-4 w-4" /> : <History className="h-4 w-4" />}
                </Button>
              )}
              <div className="relative">
                <span
                  ref={desktopHeaderToggleHaloRef}
                  aria-hidden="true"
                  className="absolute inset-0 rounded-full bg-primary/15 ring-8 ring-primary/10 shadow-[0_18px_50px_-28px_rgba(14,165,233,0.6)]"
                />
                <Button
                  ref={desktopHeaderToggleRef}
                  type="button"
                  variant="ghost"
                  size="icon"
                  onClick={() => setIsOpen((current) => !current)}
                  className="relative h-11 w-11 rounded-full border border-primary/20 bg-background/95 shadow-lg backdrop-blur"
                  aria-label={isOpen ? 'Collapse assistant panel' : 'Expand assistant panel'}
                >
                  {isOpen ? <PanelRightClose className="h-4 w-4 text-primary" /> : <PanelRightOpen className="h-4 w-4 text-primary" />}
                </Button>
              </div>
            </div>
          </div>

          {isOpen ? (
            <div ref={desktopContentRef} className="min-h-0 flex-1 p-4">
              {showHistory ? (
                <CopilotSessionManager
                  tenantId={tenantId}
                  onSelect={() => setShowHistory(false)}
                />
              ) : (
                <CopilotChat key={tenantId} tenantId={tenantId} memberId={user?.id} />
              )}
            </div>
          ) : (
            <div className="flex flex-1 flex-col items-center justify-between py-6">
              <div className="flex flex-col items-center gap-3">
                <div className="flex h-11 w-11 items-center justify-center rounded-2xl border border-border/80 bg-background/70 text-primary shadow-sm">
                  <MessageSquareText className="h-5 w-5" />
                </div>
                <div className="[writing-mode:vertical-rl] rotate-180 text-xs font-medium uppercase tracking-[0.35em] text-muted-foreground">
                  Copilot
                </div>
              </div>
              <div className="relative pb-2">
                <span
                  ref={desktopCollapsedHaloRef}
                  aria-hidden="true"
                  className="absolute inset-0 rounded-full bg-primary/15 ring-8 ring-primary/10 shadow-[0_18px_50px_-28px_rgba(14,165,233,0.7)]"
                />
                <Button
                  ref={desktopCollapsedButtonRef}
                  type="button"
                  variant="secondary"
                  size="icon"
                  onClick={() => setIsOpen(true)}
                  className="relative h-14 w-14 rounded-full border border-primary/20 bg-background/95 shadow-xl backdrop-blur"
                  aria-label="Open assistant panel"
                >
                  <PanelRightOpen className="h-4 w-4 text-primary" />
                </Button>
              </div>
            </div>
          )}
        </aside>
      </div>

      <div className="fixed bottom-5 right-5 z-[90] xl:hidden">
        <span
          ref={mobileTriggerHaloRef}
          aria-hidden="true"
          className="absolute inset-0 rounded-full bg-primary/15 ring-8 ring-primary/10 shadow-[0_18px_60px_-28px_rgba(14,165,233,0.8)]"
        />
        <Button
          ref={mobileTriggerRef}
          type="button"
          variant="secondary"
          size="icon"
          onClick={() => setIsMobileOpen(true)}
          className="relative h-14 w-14 rounded-full border border-primary/20 bg-background/95 shadow-xl backdrop-blur"
          aria-label="Open assistant panel"
        >
          <Sparkles className="h-5 w-5 text-primary" />
        </Button>
      </div>

      <div
        ref={mobileBackdropRef}
        className="fixed inset-0 z-[100] bg-slate-950/45 opacity-0 pointer-events-none xl:hidden"
        onClick={() => setIsMobileOpen(false)}
      />

      <div
        ref={mobilePanelRef}
        className="fixed inset-y-0 right-0 z-[101] flex w-full max-w-[92vw] flex-col border-l border-border/70 bg-background shadow-[-40px_0_120px_-70px_rgba(15,23,42,0.75)] xl:hidden"
      >
        <div className="flex items-center justify-between border-b border-border/70 px-4 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-primary/10 text-primary">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <p className="text-sm font-semibold">Copilot</p>
              <p className="text-xs text-muted-foreground">{subtitle}</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="ghost"
              size="icon"
              onClick={() => setShowHistory((prev) => !prev)}
              className={`h-11 w-11 rounded-full border border-primary/20 bg-background/95 shadow-lg backdrop-blur transition-colors ${
                showHistory ? 'text-primary bg-primary/10' : 'text-muted-foreground'
              }`}
            >
              {showHistory ? <MessageSquareText className="h-4 w-4" /> : <History className="h-4 w-4" />}
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              onClick={() => setIsMobileOpen(false)}
              className="relative h-11 w-11 rounded-full border border-primary/20 bg-background/95 shadow-lg backdrop-blur"
              aria-label="Close assistant panel"
            >
              <PanelRightClose className="h-4 w-4 text-primary" />
            </Button>
          </div>
        </div>

        <div className="min-h-0 flex-1 p-4">
          {showHistory ? (
            <CopilotSessionManager
              tenantId={tenantId}
              onSelect={() => setShowHistory(false)}
            />
          ) : (
            <CopilotChat key={tenantId} tenantId={tenantId} memberId={user?.id} />
          )}
        </div>
      </div>
    </>
  )
}
