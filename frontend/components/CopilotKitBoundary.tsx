'use client'

import { ReactNode, useEffect, useState } from 'react'

interface CopilotKitBoundaryProps {
  children: ReactNode
  sessionId?: string
  tenantId?: string
  /** Render the fallback until the lazy CopilotKit provider is ready.
   *  Surfaces that can mount Copilot hooks on first render (e.g. the
   *  share-portal Assistant route) must wait, or the hook runs outside
   *  its provider. */
  waitForProvider?: boolean;
  fallback?: ReactNode;
}

export function CopilotKitBoundary({
  children,
  sessionId,
  tenantId,
  waitForProvider = false,
  fallback = null,
}: CopilotKitBoundaryProps) {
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
    return <>{waitForProvider ? fallback : children}</>
  }

  return <Provider sessionId={sessionId} tenantId={tenantId}>{children}</Provider>
}
