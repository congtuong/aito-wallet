'use client'

import { CopilotKit } from '@copilotkit/react-core'
import { useAuth } from '@/lib/auth'
import { getCopilotRuntimeUrl, getAgentName, getAuthHeaders } from '@/lib/copilot'
import { ReactNode, useMemo } from 'react'

interface CopilotKitWithAuthProps {
  children: ReactNode
  sessionId?: string
}

export function CopilotKitWithAuth({ children, sessionId }: CopilotKitWithAuthProps) {
  const { accessToken } = useAuth()

  const headers = useMemo(() => getAuthHeaders(accessToken), [accessToken])

  return (
    <CopilotKit
      runtimeUrl={getCopilotRuntimeUrl()}
      agent={getAgentName()}
      headers={headers}
      threadId={sessionId}
    >
      {children}
    </CopilotKit>
  )
}
