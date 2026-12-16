'use client'

import React, { useEffect } from 'react'
import { Plus, MessageSquare, Clock, ChevronRight } from 'lucide-react'
import { useCopilotSession } from '@/lib/context/copilot-session-context'
import { Button } from '@/components/members/ui/button'
import { ScrollArea } from '@/lib/ui/scroll-area'
import { formatDistanceToNow } from 'date-fns'

interface CopilotSessionManagerProps {
  tenantId?: string
  onSelect?: () => void
}

export function CopilotSessionManager({ tenantId, onSelect }: CopilotSessionManagerProps) {
  const { sessionId, setSessionId, sessions, loading, refreshSessions, createNewSession } =
    useCopilotSession()

  // Only the history sheet needs the session list; fetching it from the app
  // shell made every page mount an extra request nobody had asked for.
  useEffect(() => {
    void refreshSessions()
  }, [refreshSessions])

  const handleNewSession = async () => {
    if (!tenantId) return
    await createNewSession(tenantId)
    if (onSelect) onSelect()
  }

  const handleSelectSession = (id: string) => {
    setSessionId(id)
    if (onSelect) onSelect()
  }

  return (
    <div className="flex flex-col h-full">
      <div className="p-4 border-b border-border/50">
        <Button
          onClick={handleNewSession}
          className="w-full justify-start gap-2 rounded-xl h-12 font-bold shadow-sm"
        >
          <Plus className="h-4 w-4" />
          New Conversation
        </Button>
      </div>

      <ScrollArea className="flex-1">
        <div className="p-2 space-y-1">
 <p className="px-3 py-2 text-xs font-medium text-muted-foreground/70">
            Past Conversations
          </p>

          {loading && sessions.length === 0 ? (
            <div className="p-4 text-center text-sm text-muted-foreground animate-pulse">
              Loading sessions...
            </div>
          ) : sessions.length === 0 ? (
            <div className="p-8 text-center text-sm text-muted-foreground italic">
              No past conversations found.
            </div>
          ) : (
            sessions.map((session) => (
              <button
                key={session.id}
                onClick={() => handleSelectSession(session.id)}
                className={`w-full flex items-start gap-3 p-3 rounded-xl transition-colors text-left group focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background ${
                  sessionId === session.id
                    ? 'bg-primary/10 border border-primary/20 shadow-sm'
                    : 'hover:bg-muted border border-transparent'
                }`}
              >
                <div className={`mt-0.5 shrink-0 h-8 w-8 rounded-lg flex items-center justify-center ${
                  sessionId === session.id ? 'bg-primary text-primary-foreground' : 'bg-muted text-muted-foreground'
                }`}>
                  <MessageSquare className="h-4 w-4" />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <p className={`text-sm font-bold truncate ${sessionId === session.id ? 'text-primary' : ''}`}>
                      {session.name || 'Conversation'}
                    </p>
                    <ChevronRight className={`h-3 w-3 shrink-0 transition-transform ${sessionId === session.id ? 'opacity-100' : 'opacity-0 group-hover:opacity-100'}`} />
                  </div>
                  <div className="flex items-center gap-1.5 mt-0.5">
                    <Clock className="h-3 w-3 text-muted-foreground/60" />
                    <p className="text-[10px] text-muted-foreground/70 font-medium">
                      {formatDistanceToNow(new Date(session.updated_at), { addSuffix: true })}
                    </p>
                  </div>
                </div>
              </button>
            ))
          )}
        </div>
      </ScrollArea>
    </div>
  )
}
