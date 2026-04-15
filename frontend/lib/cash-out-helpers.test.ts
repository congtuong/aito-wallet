import assert from 'node:assert/strict'
import { describe, test } from 'node:test'

import {
  calculateLineItemsTotal,
  createEmptyLineItem,
  getCashOutMemberShares,
  getLineItemParticipantIds,
} from './cash-out-helpers.ts'

describe('cash-out-helpers', () => {
  test('createEmptyLineItem uses provided participant defaults', () => {
    assert.deepEqual(createEmptyLineItem(['a', 'b']), {
      description: '',
      quantity: 1,
      unit_price: 0,
      participant_ids: ['a', 'b'],
    })
  })

  test('calculateLineItemsTotal sums all line amounts', () => {
    assert.equal(
      calculateLineItemsTotal([
        { description: 'Court', quantity: 1, unit_price: 300000, participant_ids: ['a', 'b', 'c'] },
        { description: 'Shuttles', quantity: 2, unit_price: 25000, participant_ids: ['a', 'b'] },
      ]),
      350000,
    )
  })

  test('getCashOutMemberShares aggregates line split rows', () => {
    assert.deepEqual(
      getCashOutMemberShares({
        id: 'cash-out-1',
        line_items: [
          {
            id: 'line-1',
            cash_out_id: 'cash-out-1',
            description: 'Court',
            quantity: 1,
            unit_price: 300000,
            amount: 300000,
            sort_order: 0,
            created_at: '2026-04-16T00:00:00Z',
            splits: [
              {
                id: 'split-1',
                cash_out_line_item_id: 'line-1',
                member_id: 'a',
                share_amount: 100000,
                created_at: '2026-04-16T00:00:00Z',
              },
              {
                id: 'split-2',
                cash_out_line_item_id: 'line-1',
                member_id: 'b',
                share_amount: 100000,
                created_at: '2026-04-16T00:00:00Z',
              },
              {
                id: 'split-3',
                cash_out_line_item_id: 'line-1',
                member_id: 'c',
                share_amount: 100000,
                created_at: '2026-04-16T00:00:00Z',
              },
            ],
          },
          {
            id: 'line-2',
            cash_out_id: 'cash-out-1',
            description: 'Shuttles',
            quantity: 2,
            unit_price: 25000,
            amount: 50000,
            sort_order: 1,
            created_at: '2026-04-16T00:00:00Z',
            splits: [
              {
                id: 'split-4',
                cash_out_line_item_id: 'line-2',
                member_id: 'a',
                share_amount: 25000,
                created_at: '2026-04-16T00:00:00Z',
              },
              {
                id: 'split-5',
                cash_out_line_item_id: 'line-2',
                member_id: 'b',
                share_amount: 25000,
                created_at: '2026-04-16T00:00:00Z',
              },
            ],
          },
        ],
      }),
      [
      { cash_out_id: 'cash-out-1', member_id: 'a', share_amount: 125000 },
      { cash_out_id: 'cash-out-1', member_id: 'b', share_amount: 125000 },
      { cash_out_id: 'cash-out-1', member_id: 'c', share_amount: 100000 },
      ],
    )
  })

  test('getLineItemParticipantIds returns unique ids', () => {
    assert.deepEqual(
      getLineItemParticipantIds({
        splits: [
          {
            id: 'split-1',
            cash_out_line_item_id: 'line-1',
            member_id: 'a',
            share_amount: 100000,
            created_at: '2026-04-16T00:00:00Z',
          },
          {
            id: 'split-2',
            cash_out_line_item_id: 'line-1',
            member_id: 'a',
            share_amount: 50000,
            created_at: '2026-04-16T00:00:00Z',
          },
          {
            id: 'split-3',
            cash_out_line_item_id: 'line-1',
            member_id: 'b',
            share_amount: 50000,
            created_at: '2026-04-16T00:00:00Z',
          },
        ],
      }),
      ['a', 'b'],
    )
  })
})
