import { describe, expect, test } from 'bun:test'

import {
  computeSuggestedPayments,
  getPendingBankSettlementTransfers,
  type SuggestedPayment,
  type MemberBalance,
} from '../settlement-transfers'
import type { TransferResponse } from '@/components/transactions/types/transfer'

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

describe('computeSuggestedPayments', () => {
  const mk = (id: string, name: string, net: number): MemberBalance => ({
    id,
    name,
    netPosition: net,
  })

  test('returns empty when everyone is balanced', () => {
    const out = computeSuggestedPayments([
      mk('a', 'A', 0),
      mk('b', 'B', 0),
    ])
    expect(out).toEqual([])
  })

  test('returns single payment when one debtor + one creditor', () => {
    const out = computeSuggestedPayments([
      mk('a', 'A', -100),
      mk('b', 'B', 100),
    ])
    expect(out).toEqual<SuggestedPayment[]>([
      { fromId: 'a', fromName: 'A', toId: 'b', toName: 'B', amount: 100 },
    ])
  })

  test('greedy: largest debtor pays largest creditor', () => {
    // A owes 300, B owes 100, C is owed 300, D is owed 100
    // Greedy: A→C 300, B→C 0 (skipped) / B→D 100
    // Note: B's creditor C has 0 left after A pays 300, so B→D 100.
    const out = computeSuggestedPayments([
      mk('a', 'A', -300),
      mk('b', 'B', -100),
      mk('c', 'C', 300),
      mk('d', 'D', 100),
    ])
    expect(out).toEqual<SuggestedPayment[]>([
      { fromId: 'a', fromName: 'A', toId: 'c', toName: 'C', amount: 300 },
      { fromId: 'b', fromName: 'B', toId: 'd', toName: 'D', amount: 100 },
    ])
  })

  test('partial settlement when amount differs', () => {
    const out = computeSuggestedPayments([
      mk('a', 'A', -150),
      mk('b', 'B', 100),
    ])
    expect(out).toEqual<SuggestedPayment[]>([
      { fromId: 'a', fromName: 'A', toId: 'b', toName: 'B', amount: 100 },
    ])
  })
})
