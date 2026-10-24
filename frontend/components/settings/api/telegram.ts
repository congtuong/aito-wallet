// Frontend API client — one namespace per domain.
import type { TelegramLinkTokenResponse, TelegramStatusResponse } from '@/components/settings/types/telegram'
import { agentsRequest } from '@/lib/api/http'

export const telegramApi = {
  getLinkToken(tenantId: string): Promise<TelegramLinkTokenResponse> {
    return agentsRequest(`/api/telegram/link-token?tenant_id=${tenantId}`)
  },

  getStatus(tenantId: string): Promise<TelegramStatusResponse> {
    return agentsRequest(`/api/telegram/status?tenant_id=${tenantId}`)
  },
}
