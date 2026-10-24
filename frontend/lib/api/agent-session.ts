// Frontend API client — one namespace per domain.
import type { AgentSessionCreate, AgentSessionListResponse, AgentSessionResponse } from '@/lib/types/agent-session'
import { request } from './http'

// --- Agent Sessions ---
export const agentSessionApi = {
  list(tenantId: string): Promise<AgentSessionListResponse> {
    return request(`/api/t/${tenantId}/agents/sessions`)
  },

  create(tenantId: string, data: AgentSessionCreate): Promise<AgentSessionResponse> {
    return request(`/api/t/${tenantId}/agents/sessions`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },
}
