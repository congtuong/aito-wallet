'use client'

import { CopilotChat } from '@/components/CopilotChat'
import { CopilotSessionManager } from '@/components/CopilotSessionManager'

interface CopilotPanelBodyProps {
  showHistory: boolean
  tenantId?: string
  memberId?: string
  onSelectSession: () => void
}

export function CopilotPanelBody({
  showHistory,
  tenantId,
  memberId,
  onSelectSession,
}: CopilotPanelBodyProps) {
  if (showHistory) {
    return (
      <CopilotSessionManager
        tenantId={tenantId}
        onSelect={onSelectSession}
      />
    )
  }

  return <CopilotChat key={tenantId} tenantId={tenantId} memberId={memberId} />
}
