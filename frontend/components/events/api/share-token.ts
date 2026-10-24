// Frontend API client — one namespace per domain.
import { request } from '@/lib/api/http'

// --- iCal share token ---
export const shareTokenApi = {
  get(tenantId: string): Promise<{ share_token: string | null }> {
    return request(`/api/tenants/${tenantId}/share-token`)
  },
  rotate(tenantId: string): Promise<{ share_token: string }> {
    return request(`/api/tenants/${tenantId}/share-token/rotate`, {
      method: 'POST',
    })
  },
}
