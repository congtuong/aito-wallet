// Frontend API types — canonical mirror of the backend schemas.

// --- Activity Log ---
export interface ActivityLogResponse {
  id: string
  tenant_id: string
  member_id: string
  member_name?: string
  action: string
  entity_type: string
  entity_id: string
  changes?: Record<string, unknown> | null
  created_at: string
}
