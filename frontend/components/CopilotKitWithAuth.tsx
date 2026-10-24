'use client'

import { CopilotKit } from '@copilotkit/react-core'
import { useAuth } from '@/components/cash-out/context/auth'
import { getCopilotRuntimeUrl, getAgentName, getAuthHeaders } from '@/lib/copilot/copilot'
import { ReactNode, useMemo } from 'react'

interface CopilotKitWithAuthProps {
  children: ReactNode
  sessionId?: string
  tenantId?: string
}

export function CopilotKitWithAuth({ children, sessionId, tenantId }: CopilotKitWithAuthProps) {
  const { accessToken } = useAuth()

  const headers = useMemo(() => {
    const h = getAuthHeaders(accessToken)
    if (tenantId) {
      h['X-Tenant-Id'] = tenantId
    }
    return h
  }, [accessToken, tenantId])

  return (
    <CopilotKit
      runtimeUrl={getCopilotRuntimeUrl()}
      agent={getAgentName()}
      headers={headers}
      threadId={sessionId}
      showDevConsole={process.env.NODE_ENV === 'development'}
      enableInspector={process.env.NODE_ENV === 'development'}
      properties={{
        tenant_id: tenantId
      }}
    >
      {children}
    </CopilotKit>
  )
}
