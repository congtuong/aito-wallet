// Frontend API client — one namespace per domain.
import type { TenantCreate, TenantListResponse, TenantResponse, TenantUpdate } from '@/components/settings/types/tenant'
import { request } from '@/lib/api/http'

// --- Tenants ---
export const tenantApi = {
  create(data: TenantCreate): Promise<TenantResponse> {
    return request('/api/tenants', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  list(): Promise<TenantListResponse[]> {
    return request('/api/tenants')
  },

  get(id: string): Promise<TenantResponse> {
    return request(`/api/tenants/${id}`)
  },

  update(id: string, data: TenantUpdate): Promise<TenantResponse> {
    return request(`/api/tenants/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },

  delete(id: string): Promise<void> {
    return request(`/api/tenants/${id}`, { method: 'DELETE' })
  },

  leave(id: string): Promise<void> {
    return request(`/api/tenants/${id}/leave`, { method: 'DELETE' })
  },

  /** Join a group with the share token from its link.
   *
   *  For someone who already has an account: the register endpoint
   *  cannot join them — it creates the account, and theirs exists. This
   *  is the join that does not create anything.
   */
  join(data: {
    share_token: string;
    tenant_id: string;
    pin?: string;
  }): Promise<TenantResponse> {
    return request('/api/tenants/join', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  setPin(id: string, pin: string): Promise<TenantResponse> {
    return request(`/api/tenants/${id}/pin`, {
      method: 'POST',
      body: JSON.stringify({ pin }),
    })
  },

  removePin(id: string): Promise<TenantResponse> {
    return request(`/api/tenants/${id}/pin`, {
      method: 'DELETE',
    })
  },
}
