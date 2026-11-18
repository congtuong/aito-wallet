// Frontend API types — canonical mirror of the backend schemas.

// --- Payments ---
export interface PaymentCreate {
  member_id: string
  amount: number
  source?: string
  description?: string
}

export interface PaymentResponse {
  id: string
  tenant_id: string
  from_member_id: string | null
  to_member_id: string
  amount: number
  source: string
  status: string
  description?: string | null
  verified_by?: string | null
  created_by?: string | null
  member_name?: string
  created_at: string
}

export interface BankTransferQRRequest {
  transfer_id: string
  bank_config_id?: string
}

export interface BankTransferQRResponse {
  transfer_id: string
  tenant_id: string
  payer_member_id: string | null
  receiver_member_id: string
  amount: number
  paid_amount?: number
  remaining_amount?: number
  description?: string | null
  transfer_content: string
  status: string
  /** Human names for the QR caption (the payer and the payee). */
  from_member_name?: string | null
  to_member_name?: string | null
  bank_name?: string | null
  bank_bin: string
  bank_account_number: string
  bank_account_name: string
  /** Short bank code for the VietQR app launcher. */
  bank_code?: string | null
  /** The creditor's personal MoMo receive link. */
  momo_link?: string | null
  qr_payload: string
  created_at: string
}
