// Frontend API types — canonical mirror of the backend schemas.
import type { CashOutCategory } from '@/lib/types/enums'
import type { CashOutLineItemCreate } from '@/components/cash-out/types/cash-out'

// --- Events ---
export interface EventCreate {
  title: string
  description?: string | null
  start_time?: string | null
  end_time?: string | null
  location?: string | null
}

export interface EventUpdate {
  title?: string
  description?: string | null
  start_time?: string | null
  end_time?: string | null
  location?: string | null
}

export interface EventVoteResponse {
  id: string
  event_id: string
  voter_member_id: string
  voter_name_snapshot: string
  vote_kind: 'yes' | 'no'
  voted_at: string
}

export interface EventListResponse {
  id: string
  title: string
  start_time: string | null
  end_time: string | null
  location: string | null
  status: 'open' | 'voting_closed' | 'converted' | 'cancelled'
  vote_count: number
  is_joined: boolean
  created_by_member_id: string
  created_by_name: string
  created_at: string
}

export interface EventDetailResponse extends EventListResponse {
  description: string | null
  voting_closed_at: string | null
  converted_at: string | null
  cash_out_id: string | null
  host_paid_by_member_id: string | null
  votes: EventVoteResponse[]
}

/** One row of the per-event RSVP roster returned by
 * GET /api/tenants/{tenantId}/events/{eventId}/members. */
export interface EventMemberRosterItem {
  member_id: string
  name: string
  vote_kind: 'yes' | 'no' | null
  voted_at: string | null
}

export interface EventMemberRosterResponse {
  event_id: string
  members: EventMemberRosterItem[]
}

/** Result of POST /api/tenants/{tenantId}/events/{eventId}/notify. */
export interface EventNotifyResponse {
  notified: number
  in_app: number
  telegram: number
  email: number
}

export type EventSplitType = 'equal' | 'custom' | 'percentage' | 'host_pays_all'

export interface EventConvertRequest {
  paid_by_member_id: string
  title?: string | null
  category: CashOutCategory
  total_amount?: number
  split_type?: EventSplitType
  line_item_description?: string
  custom_amounts?: Record<string, number> | null
  percentages?: Record<string, number> | null
  notes?: string | null
  discount_amount?: number
  line_items?: CashOutLineItemCreate[]
}

export interface EventConvertResponse {
  event: EventDetailResponse
  cash_out_id: string
}
