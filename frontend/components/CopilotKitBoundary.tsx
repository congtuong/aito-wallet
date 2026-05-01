'use client'

import { ReactNode, useEffect, useState } from 'react'

interface CopilotKitBoundaryProps {
  children: ReactNode
  sessionId?: string
  tenantId?: string
}

export function CopilotKitBoundary({ children, sessionId, tenantId }: CopilotKitBoundaryProps) {
  const [Provider, setProvider] = useState<null | ((props: CopilotKitBoundaryProps) => ReactNode)>(null)

  useEffect(() => {
    let isMounted = true

    import('./CopilotKitWithAuth').then((module) => {
      if (isMounted) {
        setProvider(() => module.CopilotKitWithAuth)
      }
    })

    return () => {
      isMounted = false
    }
  }, [])

  if (!Provider) {
    return <>{children}</>
  }

  return <Provider sessionId={sessionId} tenantId={tenantId}>{children}</Provider>
}
