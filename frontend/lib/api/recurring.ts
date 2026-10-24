// Frontend API client — one namespace per domain.
import type { RecurringCashOutCreate, RecurringCashOutResponse, RecurringCashOutUpdate } from '@/components/finance/types/recurring'
import { request } from './http'
import type { PaginatedData } from './http'

// --- Recurring ---
export const recurringApi = {
  list(tenantId: string, page: number = 1, page_size: number = 20): Promise<PaginatedData<RecurringCashOutResponse>> {
    return request(`/api/tenants/${tenantId}/recurring?page=${page}&page_size=${page_size}`)
  },

  create(
    tenantId: string,
    data: RecurringCashOutCreate,
  ): Promise<RecurringCashOutResponse> {
    return request(`/api/tenants/${tenantId}/recurring`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  update(
    tenantId: string,
    id: string,
    data: RecurringCashOutUpdate,
  ): Promise<RecurringCashOutResponse> {
    return request(`/api/tenants/${tenantId}/recurring/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },

  delete(tenantId: string, id: string): Promise<void> {
    return request(`/api/tenants/${tenantId}/recurring/${id}`, {
      method: 'DELETE',
    })
  },

  toggle(
    tenantId: string,
    id: string,
  ): Promise<RecurringCashOutResponse> {
    return request(`/api/tenants/${tenantId}/recurring/${id}/toggle`, {
      method: 'POST',
    })
  },
}
