import type {  UserBankAccountResponse  } from '@/components/settings/types/user-bank-account'

export function isBankAccountConfigured(
  account: Pick<
    UserBankAccountResponse,
    'bank_bin' | 'bank_account_number' | 'bank_account_name'
  > | null | undefined,
): boolean {
  return Boolean(
    account?.bank_bin &&
      account.bank_account_number &&
      account.bank_account_name,
  )
}

export function normalizePositiveAmount(value: string | number): number | null {
  if (typeof value === 'number') {
    return Number.isSafeInteger(value) && value > 0 ? value : null
  }

  const normalized = value.trim()
  if (!normalized) {
    return null
  }

  const amount = Number(normalized)
  return Number.isSafeInteger(amount) && amount > 0 ? amount : null
}

export function maskBankAccountNumber(value: string | null | undefined): string {
  if (!value) {
    return 'Not configured'
  }

  const trimmed = value.trim()
  if (trimmed.length <= 4) {
    return trimmed
  }

  return `••••${trimmed.slice(-4)}`
}
