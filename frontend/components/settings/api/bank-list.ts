// Frontend API client — one namespace per domain.
import type { BankOption } from '@/components/bank-configs/types/bank-list'
import { request } from '@/lib/api/http'

export const bankListApi = {
  list(): Promise<BankOption[]> {
    return request('/api/bank-list')
  },
}
