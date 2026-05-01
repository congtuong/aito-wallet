'use client'

import { useState, useRef, useEffect, useCallback } from 'react'
import gsap from 'gsap'
import { Sparkles, Send, PanelRightOpen } from 'lucide-react'
import { useCopilotChat } from '@copilotkit/react-core'
import { Button } from '@/components/ui/button'
import { TextMessage, Role } from '@copilotkit/runtime-client-gql'

interface DynamicIslandCopilotProps {
  tenantId?: string
}

type IslandState = 'COMPACT' | 'INPUT'

export function DynamicIslandCopilot({ tenantId }: DynamicIslandCopilotProps) {
  const { appendMessage } = useCopilotChat()
  const [state, setState] = useState<IslandState>('COMPACT')
  const [inputValue, setInputValue] = useState('')

  const containerRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const animateToState = useCallback((nextState: IslandState) => {
    if (!containerRef.current) return

    const tl = gsap.timeline({
      defaults: { duration: 0.5, ease: 'expo.out' }
    })

    if (nextState === 'COMPACT') {
      tl.to(containerRef.current, {
        width: '48px',
        height: '48px',
        borderRadius: '24px',
        padding: '0px',
        backgroundColor: 'rgb(2, 6, 23, 0.9)', // slate-950/90
      })
    } else if (nextState === 'INPUT') {
      tl.to(containerRef.current, {
        width: '320px',
        height: '52px',
        borderRadius: '16px',
        padding: '0 12px',
        backgroundColor: 'rgb(2, 6, 23, 0.95)',
      })
    }
  }, [])

  useEffect(() => {
    animateToState(state)
  }, [state, animateToState])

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
        className="relative flex items-center justify-center overflow-hidden border border-white/10 shadow-2xl backdrop-blur-xl transition-colors duration-300 hover:border-white/20"
        onClick={() => state === 'COMPACT' && setState('INPUT')}
      >
        <div className="flex h-full w-full items-center">
          {state === 'COMPACT' && (
            <div className="flex h-12 w-12 items-center justify-center text-primary">
              <Sparkles className="h-5 w-5 animate-pulse text-white" />
            </div>
          )}

          {state === 'INPUT' && (
            <form
              onSubmit={handleInputSubmit}
              className="flex w-full items-center gap-2"
            >
              <Sparkles className="h-4 w-4 text-primary shrink-0 text-white" />
              <input
                ref={inputRef}
                autoFocus
                className="flex-1 bg-transparent text-sm text-white placeholder:text-white/40 outline-none"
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
                  className="h-8 w-8 rounded-full text-white/70 hover:text-white hover:bg-white/10"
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
