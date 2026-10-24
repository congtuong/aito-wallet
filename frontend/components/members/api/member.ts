// Frontend API client — one namespace per domain.
import type { MemberCreate, MemberCreateResponse, MemberResponse, MemberUpdate } from '@/components/members/types/member'
import { request } from '@/lib/api/http'
import type { PaginatedData } from '@/lib/api/http'

// --- Members ---
export interface MemberListFilters {
  q?: string
  role?: string
  archived?: boolean
}

export const memberApi = {
  list(
    tenantId: string,
    page: number = 1,
    page_size: number = 20,
    filters: MemberListFilters = {},
  ): Promise<PaginatedData<MemberResponse>> {
    const params = new URLSearchParams({
      page: String(page),
      page_size: String(page_size),
    })
    if (filters.q) params.set('q', filters.q)
    if (filters.role) params.set('role', filters.role)
    if (filters.archived !== undefined && filters.archived !== null) {
      params.set('archived', String(filters.archived))
    }
    return request(`/api/tenants/${tenantId}/members?${params.toString()}`)
  },

  getById(tenantId: string, memberId: string): Promise<MemberResponse> {
    return request(`/api/tenants/${tenantId}/members/${memberId}`)
  },

  create(tenantId: string, data: MemberCreate): Promise<MemberCreateResponse> {
    return request<MemberCreateResponse>(`/api/tenants/${tenantId}/members`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  update(
    tenantId: string,
    memberId: string,
    data: MemberUpdate,
  ): Promise<MemberResponse> {
    return request(`/api/tenants/${tenantId}/members/${memberId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },

  delete(tenantId: string, memberId: string): Promise<void> {
    return request(`/api/tenants/${tenantId}/members/${memberId}`, {
      method: 'DELETE',
    })
  },

  listArchived(
    tenantId: string,
    params?: Record<string, string | number | boolean>,
  ): Promise<PaginatedData<MemberResponse>> {
    const allParams = new URLSearchParams()
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null) {
          allParams.append(key, String(value))
        }
      })
    }
    return request(`/api/tenants/${tenantId}/members/archived?${allParams.toString()}`)
  },

  restore(tenantId: string, memberId: string): Promise<MemberResponse> {
    return request(`/api/tenants/${tenantId}/members/${memberId}/restore`, {
      method: 'POST',
    })
  },

  /** Admin-only: generate a fresh PIN for a member. Returns the
   *  plaintext PIN — the backend never stores or returns it again. */
  resetPin(tenantId: string, memberId: string): Promise<{ member_id: string; pin: string }> {
    return request(`/api/tenants/${tenantId}/members/${memberId}/reset-pin`, {
      method: 'POST',
    })
  },
}
