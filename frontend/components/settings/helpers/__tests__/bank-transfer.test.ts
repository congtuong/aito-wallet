import { describe, expect, test } from 'bun:test'

import {
  isBankAccountConfigured,
  maskBankAccountNumber,
  normalizePositiveAmount,
} from '../bank-transfer'

describe('bank transfer helpers', () => {
  test('detects complete bank account configuration', () => {
    expect(
      isBankAccountConfigured({
        bank_bin: '970422',
        bank_account_number: '123456789',
        bank_account_name: 'Receiver',
      }),
    ).toBe(true)

    expect(
      isBankAccountConfigured({
        bank_bin: '970422',
        bank_account_number: '123456789',
        bank_account_name: null,
      }),
    ).toBe(false)
  })

  test('normalizes positive integer amounts', () => {
    expect(normalizePositiveAmount('120000')).toBe(120000)
    expect(normalizePositiveAmount(50000)).toBe(50000)
    expect(normalizePositiveAmount('0')).toBeNull()
    expect(normalizePositiveAmount('12.5')).toBeNull()
    expect(normalizePositiveAmount('')).toBeNull()
  })

  test('masks bank account number while preserving suffix', () => {
    expect(maskBankAccountNumber('123456789')).toBe('••••6789')
    expect(maskBankAccountNumber('1234')).toBe('1234')
    expect(maskBankAccountNumber(null)).toBe('Not configured')
  })
})
