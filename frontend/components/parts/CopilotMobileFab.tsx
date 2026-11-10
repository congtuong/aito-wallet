'use client'

import type React from 'react'
import { Sparkles } from 'lucide-react'
import { Button } from '@/components/members/ui/button'
import { cn } from '@/components/parts/helpers/utils'

interface CopilotMobileFabProps {
  triggerRef: React.RefObject<HTMLButtonElement | null>
  haloRef: React.RefObject<HTMLSpanElement | null>
  offsetClassName?: string
  onOpen: () => void
}

export function CopilotMobileFab({
  triggerRef,
  haloRef,
  offsetClassName,
  onOpen,
}: CopilotMobileFabProps) {
  return (
    <div
      className={cn(
        'fixed right-4 z-[90] xl:hidden',
        offsetClassName ?? 'bottom-5',
      )}
    >
      <span
        ref={haloRef}
        aria-hidden="true"
        className="absolute inset-0 rounded-full bg-primary/10 ring-4 ring-primary/5 shadow-glow-primary"
      />
      <Button
        ref={triggerRef}
        type="button"
        variant="secondary"
        size="icon"
        onClick={onOpen}
        className="relative h-12 w-12 rounded-full border border-primary/20 bg-card shadow-lg backdrop-blur"
        aria-label="Open assistant panel"
      >
        <Sparkles className="h-5 w-5 text-primary" />
      </Button>
    </div>
  )
}
