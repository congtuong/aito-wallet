import { describe, expect, test } from 'bun:test'

import { getPendingBankSettlementTransfers } from './settlement-transfers'
import type { TransferResponse } from './types'

const baseTransfer: TransferResponse = {
  id: 't-1',
  tenant_id: 'tenant-1',
  cash_out_id: 'cash-out-1',
  from_member_id: 'member-a',
  to_member_id: 'member-b',
  amount: 100000,
  description: 'Settlement',
  created_by: 'member-a',
  status: 'pending',
  settlement_method: 'bank_transfer',
  created_at: '2026-04-17T00:00:00Z',
}

describe('settlement transfer helpers', () => {
  test('returns only current member pending bank transfers', () => {
    const transfers: TransferResponse[] = [
      baseTransfer,
      { ...baseTransfer, id: 't-2', status: 'completed' },
      { ...baseTransfer, id: 't-3', settlement_method: 'manual' },
      { ...baseTransfer, id: 't-4', from_member_id: 'member-c' },
    ]

    expect(getPendingBankSettlementTransfers(transfers, 'member-a')).toEqual([
      baseTransfer,
    ])
  })

  test('returns empty list without current member', () => {
    expect(getPendingBankSettlementTransfers([baseTransfer], null)).toEqual([])
  })
})
