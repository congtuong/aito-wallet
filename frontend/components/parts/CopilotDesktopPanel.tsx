'use client'

import type React from 'react'
import { CopilotPanelHeader } from '@/components/parts/CopilotPanelHeader'
import { CopilotCollapsedRail } from '@/components/parts/CopilotCollapsedRail'
import { CopilotPanelBody } from '@/components/parts/CopilotPanelBody'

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
    <div className="hidden xl:flex">
      <aside
        ref={panelRef}
        className="relative flex h-screen shrink-0 flex-col border-l border-border/60 bg-card/80 shadow-xl backdrop-blur-md"
        style={{ width: isOpen ? 420 : 76 }}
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
            <CopilotPanelBody
              showHistory={showHistory}
              tenantId={tenantId}
              memberId={memberId}
              onSelectSession={onSelectSession}
            />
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
