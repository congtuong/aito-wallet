// Frontend API types — canonical mirror of the backend schemas.

export interface UserBankAccountUpdate {
  bank_bin?: string | null
  bank_account_number?: string | null
  bank_account_name?: string | null
  momo_link?: string | null
  preferred_bank_app?: string | null
}

export interface UserBankAccountResponse {
  bank_bin?: string | null
  bank_account_number?: string | null
  bank_account_name?: string | null
  momo_link?: string | null
  preferred_bank_app?: string | null
  is_configured: boolean
}
