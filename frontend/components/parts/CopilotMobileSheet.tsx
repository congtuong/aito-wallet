'use client'

import type React from 'react'
import dynamic from 'next/dynamic'
import { PanelRightClose, Sparkles } from 'lucide-react'
import { Button } from '@/components/members/ui/button'
import { CopilotHistoryToggle } from '@/components/parts/CopilotHistoryToggle'

// The chat surface pulls the CopilotKit UI + action registry (~heavy). Keep
// it out of the shell chunk and mount it only while the sheet is open.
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


interface CopilotMobileSheetProps {
  panelRef: React.RefObject<HTMLDivElement | null>
  isOpen: boolean
  subtitle: string
  showHistory: boolean
  tenantId?: string
  memberId?: string
  onToggleHistory: () => void
  onClose: () => void
  onSelectSession: () => void
}

export function CopilotMobileSheet({
  panelRef,
  isOpen,
  subtitle,
  showHistory,
  tenantId,
  memberId,
  onToggleHistory,
  onClose,
  onSelectSession,
}: CopilotMobileSheetProps) {
  return (
    <div
      ref={panelRef}
      className="fixed inset-y-0 right-0 z-[101] flex w-full max-w-[92vw] flex-col border-l border-border/60 bg-card shadow-xl xl:hidden"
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
          <CopilotHistoryToggle showHistory={showHistory} onToggle={onToggleHistory} />
          <Button
            type="button"
            variant="ghost"
            size="icon"
            onClick={onClose}
            className="relative h-11 w-11 rounded-full border border-primary/20 bg-card shadow-md backdrop-blur"
            aria-label="Close assistant panel"
          >
            <PanelRightClose className="h-4 w-4 text-primary" />
          </Button>
        </div>
      </div>

      <div className="min-h-0 flex-1 p-4">
        {isOpen ? (
          <CopilotPanelBody
            showHistory={showHistory}
            tenantId={tenantId}
            memberId={memberId}
            onSelectSession={onSelectSession}
          />
        ) : null}
      </div>
    </div>
  )
}
