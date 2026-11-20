'use client'

import { useEffect, useRef, useState } from 'react'
import { useAuth } from '@/components/cash-out/context/auth'
import { useLocale } from '@/components/members/context/locale-context'
import { usePrefersReducedMotion } from '@/components/motion/hooks/use-prefers-reduced-motion'
import { useMediaQuery } from '@/lib/hooks/use-media-query'
import {
  getInitialCopilotPanelOpen,
  persistCopilotPanelOpen,
} from '@/lib/copilot/copilot-panel'
import { CopilotDesktopPanel } from '@/components/parts/CopilotDesktopPanel'
import { CopilotMobileFab } from '@/components/parts/CopilotMobileFab'
import { CopilotMobileSheet } from '@/components/parts/CopilotMobileSheet'
import {
  animateDesktopPanel,
  attachHeaderIconHover,
  attachTiltHover,
} from '@/components/parts/copilot-panel-animations'
import { cn } from '@/components/parts/helpers/utils'

interface CopilotSidePanelProps {
  tenantId?: string
  /** Lifts the mobile FAB above a bottom nav (the share portal). */
  mobileFabOffsetClassName?: string
}

/** The one Copilot surface for the shell. Only one branch is mounted. */
export function CopilotSidePanel({
  tenantId,
  mobileFabOffsetClassName,
}: CopilotSidePanelProps) {
  const { user } = useAuth()
  const reduced = usePrefersReducedMotion()
  const [isOpen, setIsOpen] = useState(getInitialCopilotPanelOpen)
  const [showHistory, setShowHistory] = useState(false)
  const isWide = useMediaQuery('(min-width: 1280px)')
  const desktopPanelRef = useRef<HTMLDivElement | null>(null)
  const desktopContentRef = useRef<HTMLDivElement | null>(null)
  const desktopHeaderIconRef = useRef<HTMLDivElement | null>(null)
  const desktopHeaderHaloRef = useRef<HTMLSpanElement | null>(null)
  const desktopHeaderToggleRef = useRef<HTMLButtonElement | null>(null)
  const desktopHeaderToggleHaloRef = useRef<HTMLSpanElement | null>(null)
  const desktopCollapsedButtonRef = useRef<HTMLButtonElement | null>(null)
  const desktopCollapsedHaloRef = useRef<HTMLSpanElement | null>(null)

  useEffect(() => {
    persistCopilotPanelOpen(isOpen)
  }, [isOpen])

  useEffect(() => {
    // Only the desktop branch reacts here. On mobile the sheet owns its own
    // ephemeral open state; a mobile visit must not persist the desktop panel
    // open for the next wide-screen load.
    const handleOpen = () => {
      if (isWide) setIsOpen(true)
    }
    window.addEventListener('copilot-panel-open', handleOpen)
    return () => window.removeEventListener('copilot-panel-open', handleOpen)
  }, [isWide])

  useEffect(() => {
    // The panel's width is a CSS transition, and the global
    // `prefers-reduced-motion` block in globals.css already collapses every
    // transition to 0.01ms, so the width snaps under reduced motion without
    // any extra handling here.
    animateDesktopPanel(desktopPanelRef, desktopContentRef, isOpen, reduced)
  }, [isOpen, reduced])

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
    return attachTiltHover(desktopCollapsedButtonRef, desktopCollapsedHaloRef, {
      iconScale: 1.05,
      haloScale: 1.1,
      haloOpacity: 0.95,
      offsetY: -2,
    })
  }, [])

  const { t } = useLocale()
  const subtitle = user?.name
    ? t('copilot.subtitle.assisting', { name: user.name })
    : t('copilot.subtitle.default')

  if (!isWide) {
    return (
      <CopilotMobileSurface
        tenantId={tenantId}
        memberId={user?.id}
        subtitle={subtitle}
        mobileFabOffsetClassName={mobileFabOffsetClassName}
      />
    )
  }

  return (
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
  )
}

/**
 * Phone/tablet sheet.
 *
 * It owns its open state and is mounted only below 1280px, so crossing the
 * breakpoint remounts it closed. The earlier version kept `isMobileOpen` in
 * the parent: after resizing wide → narrow the sheet remounted with
 * `isMobileOpen=false`, its visibility effect never reran (the value did not
 * change), and the sheet stayed on screen while the close button toggled
 * false → false.
 */
function CopilotMobileSurface({
  tenantId,
  memberId,
  subtitle,
  mobileFabOffsetClassName,
}: {
  tenantId?: string
  memberId?: string
  subtitle: string
  mobileFabOffsetClassName?: string
}) {
  const [isMobileOpen, setIsMobileOpen] = useState(false)
  const [showHistory, setShowHistory] = useState(false)
  const mobileTriggerRef = useRef<HTMLButtonElement | null>(null)
  const mobileTriggerHaloRef = useRef<HTMLSpanElement | null>(null)

  useEffect(() => {
    const handleOpen = () => setIsMobileOpen(true)
    window.addEventListener('copilot-panel-open', handleOpen)
    return () => window.removeEventListener('copilot-panel-open', handleOpen)
  }, [])

  useEffect(() => {
    return attachTiltHover(mobileTriggerRef, mobileTriggerHaloRef, {
      iconScale: 1.04,
      haloScale: 1.08,
      haloOpacity: 0.95,
      offsetY: -3,
    })
  }, [])

  return (
    <>
      <CopilotMobileFab
        triggerRef={mobileTriggerRef}
        haloRef={mobileTriggerHaloRef}
        offsetClassName={mobileFabOffsetClassName}
        onOpen={() => setIsMobileOpen(true)}
      />

      <div
        aria-hidden="true"
        data-testid="copilot-backdrop"
        className={cn(
          'fixed inset-0 z-[100] bg-foreground/45 transition-opacity duration-300 xl:hidden',
          isMobileOpen
            ? 'opacity-100 pointer-events-auto'
            : 'opacity-0 pointer-events-none',
        )}
        onClick={() => setIsMobileOpen(false)}
      />

      <CopilotMobileSheet
        isOpen={isMobileOpen}
        subtitle={subtitle}
        showHistory={showHistory}
        tenantId={tenantId}
        memberId={memberId}
        onToggleHistory={() => setShowHistory((prev) => !prev)}
        onClose={() => setIsMobileOpen(false)}
        onSelectSession={() => setShowHistory(false)}
      />
    </>
  )
}
