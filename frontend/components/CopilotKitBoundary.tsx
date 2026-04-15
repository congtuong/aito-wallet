'use client'

import { ReactNode, useEffect, useState } from 'react'

interface CopilotKitBoundaryProps {
  children: ReactNode
}

export function CopilotKitBoundary({ children }: CopilotKitBoundaryProps) {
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

  return <Provider>{children}</Provider>
}
