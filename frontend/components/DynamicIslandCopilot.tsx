'use client'

import { useState, useRef, useEffect, useCallback } from 'react'
import gsap from 'gsap'
import { Sparkles, Send, PanelRightOpen } from 'lucide-react'
import { useCopilotChat } from '@copilotkit/react-core'
import { Button } from '@/components/ui/button'
import { TextMessage, Role } from '@copilotkit/runtime-client-gql'
import { usePrefersReducedMotion } from '@/lib/hooks/use-prefers-reduced-motion'
import { cn } from '@/lib/utils'

interface DynamicIslandCopilotProps {
  tenantId?: string
}

type IslandState = 'COMPACT' | 'INPUT'

// Real sizes are CSS-driven. The previous build animated width/height/padding
// directly via GSAP, which forced a layout reflow every state change. We
// now keep the layout static and animate only transform/opacity, which the
// compositor can paint without touching layout.
const STATE_CLASSES: Record<IslandState, string> = {
  COMPACT:
    'w-12 h-12 rounded-full bg-foreground/90 border border-border/10',
  INPUT:
    'w-80 max-w-[calc(100vw-3rem)] h-[52px] rounded-2xl bg-foreground/95 border border-border/10',
}

export function DynamicIslandCopilot({ tenantId }: DynamicIslandCopilotProps) {
  const { appendMessage } = useCopilotChat()
  const [state, setState] = useState<IslandState>('COMPACT')
  const [inputValue, setInputValue] = useState('')
  const reduced = usePrefersReducedMotion()

  const containerRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    if (reduced) {
      // No motion — let CSS handle the snap.
      gsap.set(el, { clearProps: "transform,opacity" });
      return;
    }
    // Reveal only — no layout-affecting properties.
    gsap.fromTo(
      el,
      { scale: 0.92, opacity: 0 },
      {
        scale: 1,
        opacity: 1,
        duration: 0.35,
        ease: 'expo.out',
        clearProps: 'transform,opacity',
      },
    );
  }, [state, reduced])

  const handleOpenPanel = useCallback(() => {
    window.dispatchEvent(new CustomEvent('copilot-panel-open'))
    setState('COMPACT')
  }, [])

  const handleInputSubmit = async (e?: React.FormEvent) => {
    e?.preventDefault()
    if (!inputValue.trim()) {
      handleOpenPanel()
      return
    }

    // Trigger panel first for immediate feedback
    handleOpenPanel()

    const message = new TextMessage({
      content: inputValue,
      role: Role.User,
    })

    // Send the message to the global context without blocking UI
    appendMessage(message)

    // Clear input
    setInputValue('')
  }

  return (
    <div className="fixed bottom-6 left-1/2 z-[90] -translate-x-1/2 select-none">
      <div
        ref={containerRef}
        className={cn(
          'relative flex items-center justify-center overflow-hidden shadow-2xl backdrop-blur-xl transition-colors duration-300 hover:border-border/20',
          STATE_CLASSES[state],
        )}
        onClick={() => state === 'COMPACT' && setState('INPUT')}
      >
        <div className="flex h-full w-full items-center">
          {state === 'COMPACT' && (
            <div className="flex h-12 w-12 items-center justify-center text-primary">
              {/* Static icon — animate-pulse would force continuous repaints. */}
              <Sparkles className="h-5 w-5 text-foreground" />
            </div>
          )}

          {state === 'INPUT' && (
            <form
              onSubmit={handleInputSubmit}
              className="flex w-full items-center gap-2"
            >
              <Sparkles className="h-4 w-4 text-primary shrink-0 text-foreground" />
              <input
                ref={inputRef}
                autoFocus
                className="flex-1 bg-transparent text-sm text-foreground placeholder:text-foreground/40 outline-none"
                placeholder="Ask AI assistant..."
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                onBlur={() => !inputValue && setState('COMPACT')}
              />
              <div className="flex items-center gap-1">
                <Button
                  type="submit"
                  size="icon"
                  variant="ghost"
                  className="h-8 w-8 rounded-full text-foreground/70 hover:text-foreground hover:bg-foreground/10"
                >
                  {inputValue.trim() ? <Send className="h-4 w-4" /> : <PanelRightOpen className="h-4 w-4" />}
                </Button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  )
}
