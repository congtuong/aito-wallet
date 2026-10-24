'use client'

import type React from 'react'
import { Sparkles } from 'lucide-react'
import { Button } from '@/components/members/ui/button'

interface CopilotMobileFabProps {
  triggerRef: React.RefObject<HTMLButtonElement | null>
  haloRef: React.RefObject<HTMLSpanElement | null>
  onOpen: () => void
}

export function CopilotMobileFab({
  triggerRef,
  haloRef,
  onOpen,
}: CopilotMobileFabProps) {
  return (
    <div className="fixed bottom-5 right-5 z-[90] xl:hidden">
      <span
        ref={haloRef}
        aria-hidden="true"
        className="absolute inset-0 rounded-full bg-primary/10 ring-8 ring-primary/5 shadow-glow-primary"
      />
      <Button
        ref={triggerRef}
        type="button"
        variant="secondary"
        size="icon"
        onClick={onOpen}
        className="relative h-14 w-14 rounded-full border border-primary/20 bg-card shadow-lg backdrop-blur"
        aria-label="Open assistant panel"
      >
        <Sparkles className="h-5 w-5 text-primary" />
      </Button>
    </div>
  )
}
