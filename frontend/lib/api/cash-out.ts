// Frontend API client — one namespace per domain.
import type { CashOutCreate, CashOutResponse, CashOutUpdate, TransferOwnershipRequest } from '@/components/cash-out/types/cash-out'
import { request } from './http'
import type { PaginatedData } from './http'

// --- Cash Outs ---
export const cashOutApi = {
  list(
    tenantId: string,
    params?: Record<string, string | number | boolean>
  ): Promise<PaginatedData<CashOutResponse>> {
    const allParams = new URLSearchParams()
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null) {
          allParams.append(key, String(value))
        }
      })
    }
    return request(`/api/tenants/${tenantId}/cash-outs?${allParams.toString()}`)
  },

  create(tenantId: string, data: CashOutCreate): Promise<CashOutResponse> {
    return request(`/api/tenants/${tenantId}/cash-outs`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  get(tenantId: string, id: string): Promise<CashOutResponse> {
    return request(`/api/tenants/${tenantId}/cash-outs/${id}`)
  },

  update(tenantId: string, id: string, data: CashOutUpdate): Promise<CashOutResponse> {
    return request(`/api/tenants/${tenantId}/cash-outs/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },

  delete(tenantId: string, id: string): Promise<void> {
    return request(`/api/tenants/${tenantId}/cash-outs/${id}`, { method: 'DELETE' })
  },

  approve(tenantId: string, id: string): Promise<CashOutResponse> {
    return request(`/api/tenants/${tenantId}/cash-outs/${id}/approve`, { method: 'POST' })
  },

  reject(tenantId: string, id: string): Promise<CashOutResponse> {
    return request(`/api/tenants/${tenantId}/cash-outs/${id}/reject`, { method: 'POST' })
  },

  close(tenantId: string, id: string): Promise<CashOutResponse> {
    return request(`/api/tenants/${tenantId}/cash-outs/${id}/close`, { method: 'POST' })
  },

  cancel(tenantId: string, id: string): Promise<CashOutResponse> {
    return request(`/api/tenants/${tenantId}/cash-outs/${id}/cancel`, { method: 'POST' })
  },

  resendNotifications(tenantId: string, id: string): Promise<void> {
    return request(`/api/tenants/${tenantId}/cash-outs/${id}/notify`, { method: 'POST' })
  },

  transferOwnership(tenantId: string, cashOutId: string, data: TransferOwnershipRequest): Promise<CashOutResponse> {
    return request(`/api/tenants/${tenantId}/cash-outs/${cashOutId}/transfer-ownership`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },
}
