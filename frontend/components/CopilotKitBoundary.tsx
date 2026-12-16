'use client'

import { ReactNode, useEffect, useState } from 'react'
import { useOptionalCopilotSession } from '@/lib/context/copilot-session-context'

interface CopilotKitBoundaryProps {
  children: ReactNode
  sessionId?: string
  tenantId?: string
  /** Rendered while the lazy CopilotKit provider chunk loads. */
  fallback?: ReactNode;
}

/**
 * Lazily mounts the CopilotKit provider around a copilot surface only.
 *
 * Children mount inside the provider on first render. They are deliberately
 * NOT rendered before the provider resolves: wrapping them later would change
 * the element type at this position and force React to unmount and remount
 * the whole subtree (re-running every page fetch and animation). Callers
 * should wrap only the copilot surface, never the app shell or a page.
 */
export function CopilotKitBoundary({
  children,
  sessionId,
  tenantId,
  fallback = null,
}: CopilotKitBoundaryProps) {
  const session = useOptionalCopilotSession()
  const [Provider, setProvider] = useState<null | ((props: {
    children: ReactNode
    sessionId?: string
    tenantId?: string
  }) => ReactNode)>(null)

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
    return <>{fallback}</>
  }

  return (
    <Provider sessionId={sessionId ?? session?.sessionId} tenantId={tenantId}>
      {children}
    </Provider>
  )
}
