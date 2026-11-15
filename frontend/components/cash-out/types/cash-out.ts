// Frontend API types — canonical mirror of the backend schemas.
import type { CashOutCategory, CashOutStatus } from '@/lib/types/enums'

// --- Cash Outs ---
export type SplitType = 'equal' | 'custom' | 'percentage'

export interface ParticipantScopedLineItemCreate {
  description: string
  quantity: number
  unit_price: number
  discount_amount?: number
  split_type: SplitType
  participant_ids: string[]
  custom_amounts?: Record<string, number>
  percentages?: Record<string, number>
  participant_slots?: Record<string, number>
}

export type CashOutLineItemCreate = ParticipantScopedLineItemCreate

export interface CashOutLineSplitResponse {
  id: string
  cash_out_line_item_id: string
  member_id: string
  share_amount: number
  slot_count: number
  created_at: string
}

export interface CashOutLineItemResponse {
  id: string
  cash_out_id: string
  description: string
  quantity: number
  unit_price: number
  discount_amount: number
  amount: number
  sort_order: number
  splits: CashOutLineSplitResponse[]
  created_at: string
}

export interface CashOutCreate {
  paid_by: string
  title?: string | null
  category: CashOutCategory
  discount_amount?: number
  line_items: CashOutLineItemCreate[]
  notes?: string | null
}

export interface CashOutUpdate {
  paid_by?: string
  title?: string | null
  category?: CashOutCategory
  discount_amount?: number
  line_items?: CashOutLineItemCreate[]
  notes?: string | null
}

export interface TransferOwnershipRequest {
  new_paid_by: string
}

export interface CashOutApprovalResponse {
  member_id: string
  decision: 'approve' | 'reject'
  created_at: string
}

export interface CashOutResponse {
  id: string
  tenant_id: string
  created_by: string
  paid_by: string
  title: string
  category: string
  total_amount: number
  discount_amount: number
  status: CashOutStatus
  notes?: string | null
  line_items: CashOutLineItemResponse[]
  approvals: CashOutApprovalResponse[]
  approvals_required: number
  approvals_count: number
  rejections_count: number
  created_at: string
  closed_at?: string | null
}

export interface CashOutMemberShareResponse {
  cash_out_id: string
  member_id: string
  share_amount: number
}
