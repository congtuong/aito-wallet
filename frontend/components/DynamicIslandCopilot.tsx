'use client'

import { useState, useRef, useEffect, useCallback } from 'react'
import gsap from 'gsap'
import { Sparkles, Send, PanelRightOpen } from 'lucide-react'
import { useCopilotChat } from '@copilotkit/react-core'
import { Button } from '@/components/members/ui/button'
import { TextMessage, Role } from '@copilotkit/runtime-client-gql'
import { usePrefersReducedMotion } from '@/components/motion/hooks/use-prefers-reduced-motion'
import { useMediaQuery } from '@/lib/hooks/use-media-query'
import { cn } from '@/components/parts/helpers/utils'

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
    'w-12 h-12 rounded-full bg-card border border-primary/20 shadow-glow-primary',
  INPUT:
    'w-80 max-w-[calc(100vw-3rem)] h-[52px] rounded-2xl bg-card border border-primary/20 shadow-glow-primary',
}

export function DynamicIslandCopilot(props: DynamicIslandCopilotProps) {
  // The island is only visible between md and xl. A `hidden` class still
  // mounts its CopilotKit hook and GSAP reveal, so keep it out of the phone
  // and wide-desktop trees entirely.
  const visible = useMediaQuery('(min-width: 768px) and (max-width: 1279px)')
  if (!visible) return null
  return <DynamicIslandCopilotInner {...props} />
}

function DynamicIslandCopilotInner({ tenantId }: DynamicIslandCopilotProps) {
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

  // Collapse only when the pointer actually leaves the island. The old
  // `onBlur` collapsed on the empty input as soon as the submit button took
  // focus, unmounting the form before its click landed — the island's own
  // "Open assistant panel" arrow could never open the sheet on an iPad.
  useEffect(() => {
    if (state !== 'INPUT') return
    const closeIfOutside = (event: Event) => {
      const target = event.target as Node | null
      if (target && containerRef.current?.contains(target)) return
      setState('COMPACT')
    }
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setState('COMPACT')
    }
    document.addEventListener('pointerdown', closeIfOutside)
    // iOS 12 predates Pointer Events; touchstart keeps the outside-tap close.
    document.addEventListener('touchstart', closeIfOutside, { passive: true })
    document.addEventListener('keydown', handleKey)
    return () => {
      document.removeEventListener('pointerdown', closeIfOutside)
      document.removeEventListener('touchstart', closeIfOutside)
      document.removeEventListener('keydown', handleKey)
    }
  }, [state])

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
    <div data-testid="dynamic-island" className="fixed bottom-6 left-1/2 z-[90] hidden -translate-x-1/2 select-none md:block xl:hidden">
      <div
        ref={containerRef}
        className={cn(
          'relative flex items-center justify-center overflow-hidden shadow-lg backdrop-blur-xl transition-colors duration-300 hover:border-primary/40',
          STATE_CLASSES[state],
        )}
        onClick={() => state === 'COMPACT' && setState('INPUT')}
      >
        <div className="flex h-full w-full items-center">
          {state === 'COMPACT' && (
            <div className="flex h-12 w-12 items-center justify-center">
              <Sparkles className="h-5 w-5 text-primary animate-pulse-soft" />
            </div>
          )}

          {state === 'INPUT' && (
            <form
              onSubmit={handleInputSubmit}
              className="flex w-full items-center gap-2"
            >
              <Sparkles className="h-4 w-4 text-primary shrink-0" />
              <input
                ref={inputRef}
                autoFocus
                className="flex-1 bg-transparent text-sm text-foreground placeholder:text-muted-foreground outline-none focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background"
                placeholder="Ask AI assistant..."
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
              />
              <div className="flex items-center gap-1">
                <Button
                  type="submit"
                  size="icon"
                  variant="ghost"
                  className="h-8 w-8 rounded-full text-muted-foreground hover:text-foreground hover:bg-primary/10"
                  aria-label={
                    inputValue.trim() ? "Send message" : "Open assistant panel"
                  }
                  title={inputValue.trim() ? "Send message" : "Open assistant panel"}
                >
                  {inputValue.trim() ? (
                    <Send className="h-4 w-4" aria-hidden="true" />
                  ) : (
                    <PanelRightOpen className="h-4 w-4" aria-hidden="true" />
                  )}
                </Button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  )
}
