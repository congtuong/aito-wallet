'use client'

import React, { createContext, useContext, useState, useCallback, useEffect, useMemo } from 'react'
import { agentSessionApi } from '@/lib/api'
import { AgentSessionResponse } from '../types'

interface CopilotSessionContextType {
  sessionId: string | undefined
  setSessionId: (id: string | undefined) => void
  sessions: AgentSessionResponse[]
  loading: boolean
  refreshSessions: () => Promise<void>
  createNewSession: (tenantId: string) => Promise<string>
}

const CopilotSessionContext = createContext<CopilotSessionContextType | undefined>(undefined)

export function CopilotSessionProvider({ children, tenantId }: { children: React.ReactNode, tenantId?: string }) {
  const [sessionId, setSessionId] = useState<string | undefined>(() => {
    if (typeof window !== 'undefined') {
      return localStorage.getItem('copilot-session-id') || undefined
    }
    return undefined
  })
  const [sessions, setSessions] = useState<AgentSessionResponse[]>([])
  const [loading, setLoading] = useState(false)

  const refreshSessions = useCallback(async () => {
    if (!tenantId) return
    setLoading(true)
    try {
      const data = await agentSessionApi.list(tenantId)
      setSessions(data.items)
    } catch (error) {
      console.error('Failed to load copilot sessions:', error)
    } finally {
      setLoading(false)
    }
  }, [tenantId])

  useEffect(() => {
    if (sessionId) {
      localStorage.setItem('copilot-session-id', sessionId)
    } else {
      localStorage.removeItem('copilot-session-id')
    }
  }, [sessionId])

  const createNewSession = useCallback(async (tId: string) => {
    try {
      const newSession = await agentSessionApi.create(tId, { name: 'New Conversation' })
      setSessionId(newSession.id)
      await refreshSessions()
      return newSession.id
    } catch (error) {
      console.error('Failed to create new session:', error)
      throw error
    }
  }, [refreshSessions])

  const value = useMemo(
    () => ({
      sessionId,
      setSessionId,
      sessions,
      loading,
      refreshSessions,
      createNewSession,
    }),
    [sessionId, sessions, loading, refreshSessions, createNewSession],
  )

  return (
    <CopilotSessionContext.Provider value={value}>
      {children}
    </CopilotSessionContext.Provider>
  )
}

export function useOptionalCopilotSession() {
  return useContext(CopilotSessionContext)
}

export function useCopilotSession() {
  const context = useContext(CopilotSessionContext)
  if (context === undefined) {
    throw new Error('useCopilotSession must be used within a CopilotSessionProvider')
  }
  return context
}
