// Frontend API types — canonical mirror of the backend schemas.

// --- Bank Config ---
export interface BankConfigResponse {
  id: string
  tenant_id: string
  bank_bin: string
  bank_name: string
  bank_short_name: string
  bank_account_number: string
  bank_account_name: string
  label: string | null
  is_default: boolean
  created_at: string
}
