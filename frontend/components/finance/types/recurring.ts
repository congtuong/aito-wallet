// Frontend API types — canonical mirror of the backend schemas.
import type { ParticipantScopedLineItemCreate } from '@/components/cash-out/types/cash-out'
import type { CashOutCategory } from '@/lib/types/enums'

// --- Recurring ---
export type RecurringCashOutLineItemCreate = ParticipantScopedLineItemCreate

export interface RecurringCashOutLineItemResponse extends ParticipantScopedLineItemCreate {
  amount: number
}

export interface RecurringCashOutCreate {
  paid_by: string
  title: string
  category: CashOutCategory
  discount_amount?: number
  line_items: RecurringCashOutLineItemCreate[]
  cron_pattern: string
}

export interface RecurringCashOutUpdate {
  title?: string
  discount_amount?: number
  line_items?: RecurringCashOutLineItemCreate[]
  cron_pattern?: string
}

export interface RecurringCashOutResponse {
  id: string
  tenant_id: string
  created_by: string
  paid_by: string
  title: string
  category: string
  total_amount: number
  discount_amount: number
  line_items: RecurringCashOutLineItemResponse[]
  cron_pattern: string
  next_run?: string | null
  is_active: boolean
  created_at: string
}
