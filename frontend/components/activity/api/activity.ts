// Frontend API client — one namespace per domain.
import type { ActivityLogResponse } from '@/components/members/types/activity'
import { request } from '@/lib/api/http'
import type { PaginatedData } from '@/lib/api/http'

// --- Activity Log ---
export interface ActivityListParams {
  page?: number
  page_size?: number
  event?: string
  actor?: string
  from?: string
  to?: string
}

export const activityApi = {
  list(
    tenantId: string,
    params: ActivityListParams | number = {},
    page_size: number = 20,
  ): Promise<PaginatedData<ActivityLogResponse>> {
    if (typeof params === 'number') {
      const qs = new URLSearchParams({
        page: String(params),
        page_size: String(page_size),
      })
      return request(`/api/activity/${tenantId}?${qs.toString()}`)
    }
    const allParams = new URLSearchParams()
    allParams.set('page', String(params.page ?? 1))
    allParams.set('page_size', String(params.page_size ?? page_size))
    if (params.event) allParams.set('event', params.event)
    if (params.actor) allParams.set('actor', params.actor)
    if (params.from) allParams.set('from', params.from)
    if (params.to) allParams.set('to', params.to)
    return request(`/api/activity/${tenantId}?${allParams.toString()}`)
  },
}
