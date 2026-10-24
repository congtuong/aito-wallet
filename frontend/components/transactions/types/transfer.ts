// Frontend API types — canonical mirror of the backend schemas.

// --- Transfers ---
export interface TransferCreate {
  from_member_id: string
  to_member_id: string
  amount: number
  description?: string | null
}

export interface TransferResponse {
  id: string
  tenant_id: string
  cash_out_id?: string | null
  from_member_id: string
  to_member_id: string
  amount: number
  paid_amount: number
  remaining_amount: number
  description?: string | null
  created_by: string
  status: string
  settlement_method: string
  completed_at?: string | null
  settled_by_webhook_id?: string | null
  split_id?: string | null
  created_at: string
  from_member_name?: string
  to_member_name?: string
}
