// Frontend API client — one namespace per domain.
import type { EventConvertRequest, EventConvertResponse, EventCreate, EventDetailResponse, EventListResponse, EventMemberRosterResponse, EventNotifyResponse, EventUpdate, EventVoteResponse } from '@/components/events/types/event'
import { request } from '@/lib/api/http'
import type { PaginatedData } from '@/lib/api/http'

// --- Events ---
export const eventApi = {
  list(
    tenantId: string,
    params?: Record<string, string | number | boolean>,
  ): Promise<PaginatedData<EventListResponse>> {
    const allParams = new URLSearchParams()
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null) allParams.append(key, String(value))
      })
    }
    return request(`/api/tenants/${tenantId}/events?${allParams.toString()}`)
  },
  create(tenantId: string, data: EventCreate): Promise<EventDetailResponse> {
    return request(`/api/tenants/${tenantId}/events`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },
  get(tenantId: string, id: string): Promise<EventDetailResponse> {
    return request(`/api/tenants/${tenantId}/events/${id}`)
  },
  update(tenantId: string, id: string, data: EventUpdate): Promise<EventDetailResponse> {
    return request(`/api/tenants/${tenantId}/events/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },
  delete(tenantId: string, id: string): Promise<void> {
    return request(`/api/tenants/${tenantId}/events/${id}`, { method: 'DELETE' })
  },
  closeVoting(tenantId: string, id: string): Promise<EventDetailResponse> {
    return request(`/api/tenants/${tenantId}/events/${id}/close-voting`, { method: 'POST' })
  },
  vote(
    tenantId: string,
    id: string,
    voteKind: 'yes' | 'no' = 'yes',
  ): Promise<EventVoteResponse> {
    return request(`/api/tenants/${tenantId}/events/${id}/vote`, {
      method: 'POST',
      body: JSON.stringify({ vote_kind: voteKind }),
    })
  },
  unvote(tenantId: string, id: string): Promise<void> {
    return request(`/api/tenants/${tenantId}/events/${id}/vote`, { method: 'DELETE' })
  },
  /** Per-member RSVP roster for one event. */
  listMembers(tenantId: string, eventId: string): Promise<EventMemberRosterResponse> {
    return request(`/api/tenants/${tenantId}/events/${eventId}/members`)
  },
  /** Re-send a reminder about this event to the rest of the tenant. */
  notify(tenantId: string, id: string): Promise<EventNotifyResponse> {
    return request(`/api/tenants/${tenantId}/events/${id}/notify`, {
      method: 'POST',
    })
  },
  /** Host/admin records an RSVP for a member who has not answered. */
  setMemberVote(
    tenantId: string,
    id: string,
    memberId: string,
    voteKind: 'yes' | 'no',
  ): Promise<EventVoteResponse> {
    return request(`/api/tenants/${tenantId}/events/${id}/votes`, {
      method: 'POST',
      body: JSON.stringify({ member_id: memberId, vote_kind: voteKind }),
    })
  },
  /** Host/admin clears a member's RSVP so they count as not answered again. */
  removeMemberVote(
    tenantId: string,
    id: string,
    memberId: string,
  ): Promise<void> {
    return request(`/api/tenants/${tenantId}/events/${id}/votes/${memberId}`, {
      method: 'DELETE',
    })
  },
  convert(tenantId: string, id: string, data: EventConvertRequest): Promise<EventConvertResponse> {
    return request(`/api/tenants/${tenantId}/events/${id}/convert`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },
}
