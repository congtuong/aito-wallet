'use client'

import type React from 'react'
import { PanelRightClose, PanelRightOpen, Sparkles } from 'lucide-react'
import { Button } from '@/components/members/ui/button'
import { CopilotHistoryToggle } from '@/components/parts/CopilotHistoryToggle'

interface CopilotPanelHeaderProps {
  isOpen: boolean
  showHistory: boolean
  subtitle: string
  headerIconRef: React.RefObject<HTMLDivElement | null>
  headerHaloRef: React.RefObject<HTMLSpanElement | null>
  toggleRef: React.RefObject<HTMLButtonElement | null>
  toggleHaloRef: React.RefObject<HTMLSpanElement | null>
  onToggleHistory: () => void
  onToggleOpen: () => void
}

export function CopilotPanelHeader({
  isOpen,
  showHistory,
  subtitle,
  headerIconRef,
  headerHaloRef,
  toggleRef,
  toggleHaloRef,
  onToggleHistory,
  onToggleOpen,
}: CopilotPanelHeaderProps) {
  return (
    <div className="flex items-center justify-between border-b border-border/70 px-4 py-4">
      <div className={`min-w-0 transition-opacity duration-200 ${isOpen ? 'opacity-100' : 'opacity-0'}`}>
        <div className="flex items-center gap-4">
          <div className="relative">
            <span
              ref={headerHaloRef}
              aria-hidden="true"
              className="absolute inset-0 rounded-full bg-primary/10 ring-8 ring-primary/5 shadow-glow-primary"
            />
            <div
              ref={headerIconRef}
              className="relative flex h-10 w-10 items-center justify-center rounded-full border border-primary/20 bg-card text-primary shadow-md backdrop-blur"
            >
              <Sparkles className="h-4 w-4" />
            </div>
          </div>
          <div>
            <p className="text-sm font-semibold">Copilot</p>
            <p className="text-xs text-muted-foreground">{subtitle}</p>
          </div>
        </div>
      </div>

      <div className="flex items-center gap-2 relative shrink-0">
        {isOpen && (
          <CopilotHistoryToggle
            showHistory={showHistory}
            title={showHistory ? 'Back to Chat' : 'Chat History'}
            onToggle={onToggleHistory}
          />
        )}
        <div className="relative">
          <span
            ref={toggleHaloRef}
            aria-hidden="true"
            className="absolute inset-0 rounded-full bg-primary/10 ring-8 ring-primary/5 shadow-glow-primary"
          />
          <Button
            ref={toggleRef}
            type="button"
            variant="ghost"
            size="icon"
            onClick={onToggleOpen}
            className="relative h-11 w-11 rounded-full border border-primary/20 bg-card shadow-md backdrop-blur"
            aria-label={isOpen ? 'Collapse assistant panel' : 'Expand assistant panel'}
          >
            {isOpen ? <PanelRightClose className="h-4 w-4 text-primary" /> : <PanelRightOpen className="h-4 w-4 text-primary" />}
          </Button>
        </div>
      </div>
    </div>
  )
}
