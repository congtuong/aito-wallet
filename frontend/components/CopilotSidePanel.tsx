'use client'

import { useEffect, useMemo, useRef, useState } from 'react'
import gsap from 'gsap'
import { useAuth } from '@/components/cash-out/context/auth'
import { usePrefersReducedMotion } from '@/components/motion/hooks/use-prefers-reduced-motion'
import {
  getInitialCopilotPanelOpen,
  persistCopilotPanelOpen,
} from '@/lib/copilot/copilot-panel'
import { CopilotDesktopPanel } from '@/components/parts/CopilotDesktopPanel'
import { CopilotMobileFab } from '@/components/parts/CopilotMobileFab'
import { CopilotMobileSheet } from '@/components/parts/CopilotMobileSheet'
import {
  animateDesktopPanel,
  animateMobilePanel,
  attachHeaderIconHover,
  attachTiltHover,
} from '@/components/parts/copilot-panel-animations'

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
    // The panel's width is a CSS transition, and the global
    // `prefers-reduced-motion` block in globals.css already collapses every
    // transition to 0.01ms, so the width snaps under reduced motion without
    // any extra handling here. GSAP only drives the content's transforms.
    animateDesktopPanel(desktopPanelRef, desktopContentRef, isOpen)
  }, [isOpen, reduced])

  useEffect(() => {
    if (reduced) {
      gsap.set(mobilePanelRef.current, { xPercent: isMobileOpen ? 0 : 100, opacity: isMobileOpen ? 1 : 0.85 })
      gsap.set(mobileBackdropRef.current, { opacity: isMobileOpen ? 1 : 0 })
      return
    }
    animateMobilePanel(mobilePanelRef, mobileBackdropRef, isMobileOpen)
  }, [isMobileOpen, reduced])

  useEffect(() => {
    return attachHeaderIconHover(desktopHeaderIconRef, desktopHeaderHaloRef, reduced)
  }, [reduced])

  useEffect(() => {
    return attachTiltHover(desktopHeaderToggleRef, desktopHeaderToggleHaloRef, {
      iconScale: 1.04,
      haloScale: 1.08,
      haloOpacity: 0.95,
      offsetY: -2,
    })
  }, [])

  useEffect(() => {
    return attachTiltHover(mobileTriggerRef, mobileTriggerHaloRef, {
      iconScale: 1.04,
      haloScale: 1.08,
      haloOpacity: 0.95,
      offsetY: -3,
    })
  }, [])

  useEffect(() => {
    return attachTiltHover(desktopCollapsedButtonRef, desktopCollapsedHaloRef, {
      iconScale: 1.05,
      haloScale: 1.1,
      haloOpacity: 0.95,
      offsetY: -2,
    })
  }, [])

  const subtitle = useMemo(() => {
    if (user?.name) {
      return `Assisting ${user.name} in current tenant`
    }

    return 'AI Assistant for expenses, transfers, and reports'
  }, [user?.name])

  return (
    <>
      <CopilotDesktopPanel
        isOpen={isOpen}
        showHistory={showHistory}
        subtitle={subtitle}
        tenantId={tenantId}
        memberId={user?.id}
        panelRef={desktopPanelRef}
        contentRef={desktopContentRef}
        headerIconRef={desktopHeaderIconRef}
        headerHaloRef={desktopHeaderHaloRef}
        toggleRef={desktopHeaderToggleRef}
        toggleHaloRef={desktopHeaderToggleHaloRef}
        collapsedButtonRef={desktopCollapsedButtonRef}
        collapsedHaloRef={desktopCollapsedHaloRef}
        onToggleHistory={() => setShowHistory((prev) => !prev)}
        onToggleOpen={() => setIsOpen((current) => !current)}
        onSelectSession={() => setShowHistory(false)}
      />

      <CopilotMobileFab
        triggerRef={mobileTriggerRef}
        haloRef={mobileTriggerHaloRef}
        onOpen={() => setIsMobileOpen(true)}
      />

      <div
        ref={mobileBackdropRef}
        className="fixed inset-0 z-[100] bg-foreground/45 opacity-0 pointer-events-none xl:hidden"
        onClick={() => setIsMobileOpen(false)}
      />

      <CopilotMobileSheet
        panelRef={mobilePanelRef}
        subtitle={subtitle}
        showHistory={showHistory}
        tenantId={tenantId}
        memberId={user?.id}
        onToggleHistory={() => setShowHistory((prev) => !prev)}
        onClose={() => setIsMobileOpen(false)}
        onSelectSession={() => setShowHistory(false)}
      />
    </>
  )
}
