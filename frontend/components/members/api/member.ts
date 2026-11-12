// Frontend API client — one namespace per domain.
import type { MemberCreate, MemberCreateResponse, MemberMeResponse, MemberResponse, MemberUpdate } from '@/components/members/types/member'
import { request } from '@/lib/api/http'
import type { PaginatedData } from '@/lib/api/http'
import { fetchAllPages } from '@/lib/api/pagination'

// --- Members ---
export interface MemberListFilters {
  q?: string
  role?: string
  archived?: boolean
}

/** The backend's per-page ceiling for members. */
const MEMBERS_PAGE_SIZE = 100

function listMembers(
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
}

export const memberApi = {
  list(
    tenantId: string,
    page: number = 1,
    page_size: number = 20,
    filters: MemberListFilters = {},
  ): Promise<PaginatedData<MemberResponse>> {
    return listMembers(tenantId, page, page_size, filters)
  },

  /** Every member matching *filters*, walking the server pages. Pickers and
   *  participant lists need the whole roster: the default first page hides
   *  everyone past member 20. */
  listAll(
    tenantId: string,
    filters: MemberListFilters = {},
  ): Promise<MemberResponse[]> {
    return fetchAllPages((page) =>
      listMembers(tenantId, page, MEMBERS_PAGE_SIZE, filters),
    )
  },

  /** The caller's own membership in this tenant (role + contact). */
  me(tenantId: string): Promise<MemberMeResponse> {
    return request(`/api/tenants/${tenantId}/members/me`)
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

  /** Admin-only: merge a member (source) into another member (target).
   *  Moves every expense/transfer/note/event reference, then archives the
   *  source with ``archived_reason="merged_into:<target>"``. */
  merge(
    tenantId: string,
    sourceMemberId: string,
    targetMemberId: string,
  ): Promise<MemberResponse> {
    return request(
      `/api/tenants/${tenantId}/members/${sourceMemberId}/merge`,
      {
        method: 'POST',
        body: JSON.stringify({ target_member_id: targetMemberId }),
      },
    )
  },

  /** Admin-only: generate a fresh PIN for a member. Returns the
   *  plaintext PIN — the backend never stores or returns it again. */
  resetPin(tenantId: string, memberId: string): Promise<{ member_id: string; pin: string }> {
    return request(`/api/tenants/${tenantId}/members/${memberId}/reset-pin`, {
      method: 'POST',
    })
  },

  /** Member-facing: set, initialize or change the caller's own PIN.
   *  `currentPin` is required once the member already has a PIN — the
   *  backend answers 403 `current_pin_required` (missing) or
   *  403 `invalid_current_pin` (wrong). */
  setMyPin(
    tenantId: string,
    pin: string,
    currentPin?: string,
    emailCode?: string,
  ): Promise<{ ok: boolean }> {
    return request(`/api/tenants/${tenantId}/members/me/pin`, {
      method: 'POST',
      body: JSON.stringify({
        pin,
        ...(currentPin === undefined ? {} : { current_pin: currentPin }),
        ...(emailCode === undefined ? {} : { email_code: emailCode }),
      }),
    })
  },

  /** Member-facing: ask the backend to email the code that confirms a
   *  PIN change. Only a member with an account has one to confirm with. */
  sendMyPinCode(tenantId: string): Promise<{ email_sent: boolean }> {
    return request(`/api/tenants/${tenantId}/members/me/pin/code`, {
      method: 'POST',
    })
  },

  /** Admin-only: set a chosen six-digit PIN for a member. The admin
   *  picks the digits, so nothing is revealed afterwards. */
  setMemberPin(
    tenantId: string,
    memberId: string,
    pin: string,
  ): Promise<{ ok: boolean }> {
    return request(`/api/tenants/${tenantId}/members/${memberId}/set-pin`, {
      method: 'POST',
      body: JSON.stringify({ pin }),
    })
  },
}
