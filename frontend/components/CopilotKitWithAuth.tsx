'use client'

import { CopilotKit } from '@copilotkit/react-core'
import { useAuth } from '@/lib/auth'
import { getCopilotRuntimeUrl, getAgentName, getAuthHeaders } from '@/lib/copilot'
import { ReactNode, useMemo } from 'react'

interface CopilotKitWithAuthProps {
  children: ReactNode
}

export function CopilotKitWithAuth({ children }: CopilotKitWithAuthProps) {
  const { token } = useAuth()

  const headers = useMemo(() => getAuthHeaders(token), [token])

  return (
    <CopilotKit
      runtimeUrl={getCopilotRuntimeUrl()}
      agent={getAgentName()}
      headers={headers}
    >
      {children}
    </CopilotKit>
  )
}
