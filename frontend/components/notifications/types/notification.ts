// Frontend API types — canonical mirror of the backend schemas.

// --- Notifications ---
export interface NotificationAction {
  id: string
  label: string
  url: string
  method: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH'
  variant: 'default' | 'destructive' | 'outline' | 'secondary' | 'ghost' | 'link'
  payload?: Record<string, unknown>
}

export interface NotificationMetadata {
  actions?: NotificationAction[]
  batch_id?: string
  [key: string]: unknown
}

export interface NotificationResponse {
  id: string
  tenant_id: string
  member_id: string
  type: string
  title: string
  message?: string | null
  tenant_name?: string | null
  notif_metadata?: NotificationMetadata | null
  is_read: boolean
  created_at: string
}
