// Frontend API client — one namespace per domain.
import type { TransferResponse } from '@/components/transactions/types/transfer'
import type { DebtSummaryResponse } from '@/components/members/types/settlement'
import { request } from '@/lib/api/http'
import type { PaginatedData } from '@/lib/api/http'

// --- Transfers ---
export const transferApi = {
  list(tenantId: string, page: number = 1, page_size: number = 20, status?: string, search?: string): Promise<PaginatedData<TransferResponse>> {
    const params = new URLSearchParams({ page: String(page), page_size: String(page_size) })
    if (status) params.set("status", status)
    if (search) params.set("search", search)
    return request(`/api/transfers/${tenantId}?${params}`)
  },

  debtSummary(tenantId: string): Promise<DebtSummaryResponse> {
    return request(`/api/transfers/${tenantId}/debt-summary`)
  },

  update(
    tenantId: string,
    transferId: string,
    data: { status?: string; amount?: number; description?: string },
  ): Promise<TransferResponse> {
    return request(`/api/transfers/${tenantId}/${transferId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },

  delete(tenantId: string, transferId: string): Promise<void> {
    return request(`/api/transfers/${tenantId}/${transferId}`, {
      method: 'DELETE',
    })
  },
}
