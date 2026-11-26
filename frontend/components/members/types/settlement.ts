// Frontend API types — canonical mirror of the backend schemas.

// --- Settlements ---
export interface DebtPair {
  from_member_id?: string | null
  to_member_id: string
  to_member_name: string
  total_amount: number
  paid_amount: number
  remaining_amount: number
  transfer_count: number
  transfers?: TransferInPair[]
}

export interface TransferInPair {
  id: string
  amount: number
  paid_amount: number
  remaining_amount: number
  description: string | null
  status: string
  created_at: string
  /** The expense this settlement was split from. */
  cash_out_id?: string | null
  cash_out_title?: string | null
}

export interface SettlementBatchResponse {
  id: string
  tenant_id: string
  from_member_id: string
  to_member_id: string
  total_amount: number
  paid_amount: number
  remaining_amount: number
  transfer_count: number
  status: string
  bank_config_id: string | null
  paid_at: string | null
  created_by: string
  transfer_ids: string[]
  from_member_name: string
  to_member_name: string
}

export interface SettlementQrResponse {
  batch: SettlementBatchResponse
  qr_payload: string | null
  transfer_content?: string | null
  /** The debtor's deliverable address; null when the policy has none. */
  debtor_email?: string | null
  /** Why `debtor_email` is null: no_account | no_email | opted_out | email_disabled. */
  debtor_email_reason?: string | null
  bank_details: {
    bank_bin: string
    bank_account_number: string
    bank_account_name: string
    bank_code?: string | null
    momo_link?: string | null
  } | null
}

export interface SettlementPaymentRequestResponse {
  queued: boolean
  email: string
  remaining_amount: number
  transfer_count: number
}

export interface SettlementCreateRequest {
  to_member_id: string
  bank_config_id?: string | null
  from_member_id?: string | null
  /** Net both directions before creating the batch. */
  net?: boolean
}

export type SettlementScope = 'participant' | 'tenant'

export interface NetDebtPair {
  from_member_id: string
  to_member_id: string
  from_member_name: string
  to_member_name: string
  net_amount: number
}

export interface BulkCreateRequest {
  scope: 'self' | 'tenant'
  bank_config_id?: string | null
}

export interface DebtSummaryResponse {
  total_pending_amount: number
  total_remaining_amount: number
  pending_count: number
  progressing_count: number
  partially_paid_count: number
  my_pending_amount: number
  my_remaining_amount: number
  my_credit: number
  my_balance: number
}

export interface AllPairsResponse {
  /** Pairs where the member is the debtor — they owe each counterparty. */
  owed: DebtPair[]
  /** Pairs where the member is the creditor — counterparties owe them. */
  owed_by: DebtPair[]
}
