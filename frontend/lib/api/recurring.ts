// Frontend API client — one namespace per domain.
import type { RecurringCashOutCreate, RecurringCashOutResponse, RecurringCashOutUpdate } from '@/components/finance/types/recurring'
import { request } from './http'
import type { PaginatedData } from './http'

// --- Recurring ---
export interface RecurringListFilters {
  is_active?: boolean
}

export const recurringApi = {
  list(
    tenantId: string,
    page: number = 1,
    page_size: number = 20,
    filters: RecurringListFilters = {},
  ): Promise<PaginatedData<RecurringCashOutResponse>> {
    const params = new URLSearchParams({
      page: String(page),
      page_size: String(page_size),
    })
    if (filters.is_active !== undefined) {
      params.set('is_active', String(filters.is_active))
    }
    return request(`/api/tenants/${tenantId}/recurring?${params.toString()}`)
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
