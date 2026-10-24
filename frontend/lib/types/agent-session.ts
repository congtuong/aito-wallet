// Frontend API types — canonical mirror of the backend schemas.

// --- Agent Sessions ---
export interface AgentSessionCreate {
  name?: string
  channel?: string
}

export interface AgentSessionResponse {
  id: string
  tenant_id: string
  member_id: string
  name?: string | null
  channel: string
  messages?: string | null
  updated_at: string
}

export interface AgentSessionListResponse {
  items: AgentSessionResponse[]
  total: number
}
