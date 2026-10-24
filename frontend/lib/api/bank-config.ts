// Frontend API client — one namespace per domain.
import type { BankConfigResponse } from '@/components/transactions/types/bank-config'
import { request } from './http'

// --- Bank Configs ---
export const bankConfigApi = {
  list(tenantId: string): Promise<BankConfigResponse[]> {
    return request(`/api/tenants/${tenantId}/bank-configs`)
  },
}
