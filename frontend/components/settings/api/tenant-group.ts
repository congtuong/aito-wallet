// Frontend API client — one namespace per domain.
import type { TenantGroupLinkTokenResponse } from '@/components/settings/types/telegram-group'
import { request } from '@/lib/api/http'

export const tenantGroupApi = {
  /** Generate a single-use 10-minute token for `/link_group <token>`. */
  createGroupLinkToken(
    tenantId: string,
  ): Promise<TenantGroupLinkTokenResponse> {
    return request(
      `/api/tenants/${tenantId}/telegram/group-link-token`,
      { method: 'POST' },
    )
  },
}
