import { describe, expect, test } from 'bun:test'
import { extractSettlementQrItems } from '../parts/settlement-qr-payload'

const item = (id: string, to: string) => ({
  batch_id: id,
  total_amount: 50000,
  transfer_count: 1,
  transfer_content: `STL${id}`,
  bank_bin: '970436',
  bank_account_number: '123',
  bank_account_name: 'ACME',
  qr_payload: 'EMV-PAYLOAD',
  to_member_name: to,
  from_member_name: 'Me',
})

describe('extractSettlementQrItems', () => {
  test('settle_all_debts shape yields one card', () => {
    const items = extractSettlementQrItems({
      success: true,
      data: item('b1', 'Bob'),
    })
    expect(items).toHaveLength(1)
    expect(items[0].to_member_name).toBe('Bob')
  })

  test('bulk_create_net_settlements shape yields one card per creditor', () => {
    const items = extractSettlementQrItems({
      success: true,
      data: {
        batches: [item('b1', 'Bob'), item('b2', 'Alice')],
      },
    })
    expect(items).toHaveLength(2)
    expect(items.map((i) => i.to_member_name)).toEqual(['Bob', 'Alice'])
  })

  test('ignores malformed entries', () => {
    const items = extractSettlementQrItems({
      data: { batches: [item('b1', 'Bob'), { batch_id: 'x' }] },
    })
    expect(items).toHaveLength(1)
  })
})
