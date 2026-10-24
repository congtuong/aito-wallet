'use client'

import type React from 'react'
import { MessageSquareText, PanelRightOpen } from 'lucide-react'
import { Button } from '@/components/members/ui/button'

interface CopilotCollapsedRailProps {
  collapsedButtonRef: React.RefObject<HTMLButtonElement | null>
  collapsedHaloRef: React.RefObject<HTMLSpanElement | null>
  onOpen: () => void
}

export function CopilotCollapsedRail({
  collapsedButtonRef,
  collapsedHaloRef,
  onOpen,
}: CopilotCollapsedRailProps) {
  return (
    <div className="flex flex-1 flex-col items-center justify-between py-6">
      <div className="flex flex-col items-center gap-3">
        <div className="flex h-11 w-11 items-center justify-center rounded-2xl border border-border/80 bg-card/70 text-primary shadow-sm">
          <MessageSquareText className="h-5 w-5" />
        </div>
        <div className="[writing-mode:vertical-rl] rotate-180 text-xs font-medium uppercase tracking-[0.35em] text-muted-foreground">
          Copilot
        </div>
      </div>
      <div className="relative pb-2">
        <span
          ref={collapsedHaloRef}
          aria-hidden="true"
          className="absolute inset-0 rounded-full bg-primary/10 ring-8 ring-primary/5 shadow-glow-primary"
        />
        <Button
          ref={collapsedButtonRef}
          type="button"
          variant="secondary"
          size="icon"
          onClick={onOpen}
          className="relative h-14 w-14 rounded-full border border-primary/20 bg-card shadow-lg backdrop-blur"
          aria-label="Open assistant panel"
        >
          <PanelRightOpen className="h-4 w-4 text-primary" />
        </Button>
      </div>
    </div>
  )
}
