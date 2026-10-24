// Frontend API client — one namespace per domain.
import type { UserBankAccountResponse, UserBankAccountUpdate } from '@/components/settings/types/user-bank-account'
import { request } from '@/lib/api/http'

export const userBankAccountApi = {
  get(): Promise<UserBankAccountResponse> {
    return request('/api/auth/me/bank-account')
  },

  update(data: UserBankAccountUpdate): Promise<UserBankAccountResponse> {
    return request('/api/auth/me/bank-account', {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },
}
