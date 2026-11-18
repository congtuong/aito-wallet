// Public action links (email / Telegram buttons) — no session required.
import { request } from './http'

export interface ActionPreview {
  action: 'approve' | 'reject' | 'confirm' | 'join' | 'decline'
  description?: string
  target_type: 'cash_out' | 'transfer' | 'settlement' | 'event'
  title: string
  message: string
  member_name: string
  depositor_name?: string | null
  expires_at: string
}

export const actionApi = {
  preview(token: string): Promise<ActionPreview> {
    return request(`/api/notifications/actions/${encodeURIComponent(token)}`)
  },

  run(token: string): Promise<{ target_status: string; decision: string }> {
    return request(`/api/notifications/actions/${encodeURIComponent(token)}`, {
      method: 'POST',
    })
  },
}
