'use client'

import type React from 'react'
import dynamic from 'next/dynamic'
import { CopilotPanelHeader } from '@/components/parts/CopilotPanelHeader'
import { CopilotCollapsedRail } from '@/components/parts/CopilotCollapsedRail'
import { CopilotKitBoundary } from '@/components/CopilotKitBoundary'

// The chat surface is its own chunk; it is rendered only while the panel is
// open, so a closed panel never pays to parse or mount CopilotKit's UI.
const CopilotPanelBody = dynamic(
  () => import('./CopilotPanelBody').then((m) => m.CopilotPanelBody),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-32 items-center justify-center text-xs text-muted-foreground">
        Đang tải trợ lý…
      </div>
    ),
  },
)


interface CopilotDesktopPanelProps {
  isOpen: boolean
  showHistory: boolean
  subtitle: string
  tenantId?: string
  memberId?: string
  panelRef: React.RefObject<HTMLDivElement | null>
  contentRef: React.RefObject<HTMLDivElement | null>
  headerIconRef: React.RefObject<HTMLDivElement | null>
  headerHaloRef: React.RefObject<HTMLSpanElement | null>
  toggleRef: React.RefObject<HTMLButtonElement | null>
  toggleHaloRef: React.RefObject<HTMLSpanElement | null>
  collapsedButtonRef: React.RefObject<HTMLButtonElement | null>
  collapsedHaloRef: React.RefObject<HTMLSpanElement | null>
  onToggleHistory: () => void
  onToggleOpen: () => void
  onSelectSession: () => void
}

export function CopilotDesktopPanel({
  isOpen,
  showHistory,
  subtitle,
  tenantId,
  memberId,
  panelRef,
  contentRef,
  headerIconRef,
  headerHaloRef,
  toggleRef,
  toggleHaloRef,
  collapsedButtonRef,
  collapsedHaloRef,
  onToggleHistory,
  onToggleOpen,
  onSelectSession,
}: CopilotDesktopPanelProps) {
  return (
    <div className="hidden h-full xl:flex">
      <aside
        ref={panelRef}
        className="duo-glass relative flex h-full shrink-0 flex-col overflow-hidden rounded-[var(--duo-radius)] transition-[width] duration-300 ease-[var(--ease-expo)]"
        style={{ width: isOpen ? 400 : 72 }}
      >
        <CopilotPanelHeader
          isOpen={isOpen}
          showHistory={showHistory}
          subtitle={subtitle}
          headerIconRef={headerIconRef}
          headerHaloRef={headerHaloRef}
          toggleRef={toggleRef}
          toggleHaloRef={toggleHaloRef}
          onToggleHistory={onToggleHistory}
          onToggleOpen={onToggleOpen}
        />

        {isOpen ? (
          <div ref={contentRef} className="min-h-0 flex-1 p-4">
            <CopilotKitBoundary
              tenantId={tenantId}
              fallback={
                <div className="flex h-32 items-center justify-center text-xs text-muted-foreground">
                  Đang tải trợ lý…
                </div>
              }
            >
              <CopilotPanelBody
                showHistory={showHistory}
                tenantId={tenantId}
                memberId={memberId}
                onSelectSession={onSelectSession}
              />
            </CopilotKitBoundary>
          </div>
        ) : (
          <CopilotCollapsedRail
            collapsedButtonRef={collapsedButtonRef}
            collapsedHaloRef={collapsedHaloRef}
            onOpen={onToggleOpen}
          />
        )}
      </aside>
    </div>
  )
}
