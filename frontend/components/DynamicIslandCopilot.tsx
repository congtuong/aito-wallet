'use client'

import dynamic from 'next/dynamic'
import { CopilotKitBoundary } from '@/components/CopilotKitBoundary'
import { useMediaQuery } from '@/lib/hooks/use-media-query'

interface DynamicIslandCopilotProps {
  tenantId?: string
}

// The hook-bearing island pulls CopilotKit's core + runtime client. Keep it
// in its own chunk so phones and wide desktops never download it.
const DynamicIslandCopilotInner = dynamic(
  () =>
    import('./DynamicIslandCopilotInner').then(
      (module) => module.DynamicIslandCopilotInner,
    ),
  { ssr: false },
)

export function DynamicIslandCopilot(props: DynamicIslandCopilotProps) {
  // The island is only visible between md and xl. A `hidden` class still
  // mounts its CopilotKit hook and GSAP reveal, so keep it out of the phone
  // and wide-desktop trees entirely.
  const visible = useMediaQuery('(min-width: 768px) and (max-width: 1279px)')
  if (!visible) return null
  return (
    <CopilotKitBoundary tenantId={props.tenantId}>
      <DynamicIslandCopilotInner />
    </CopilotKitBoundary>
  )
}
