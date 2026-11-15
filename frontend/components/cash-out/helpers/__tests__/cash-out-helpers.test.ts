import assert from 'node:assert/strict'
import { describe, test } from 'node:test'

import {
  buildLineItemSubmission,
  calculateLineItemsTotal,
  createEmptyLineItem,
  lineItemSubtotal,
  createLineItemFromResponse,
  getCashOutMemberShares,
  getLineItemParticipantIds,
} from '../cash-out-helpers'

describe('cash-out-helpers', () => {
  test('createEmptyLineItem uses provided participant defaults', () => {
    assert.deepEqual(createEmptyLineItem(['a', 'b']), {
      description: '',
      quantity: 1,
      unit_price: 0,
      discount_amount: 0,
      split_type: 'equal',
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

  test('calculateLineItemsTotal subtracts line discount_amount', () => {
    assert.equal(
      calculateLineItemsTotal([
        {
          description: 'Court',
          quantity: 1,
          unit_price: 120000,
          discount_amount: 20000,
          participant_ids: ['a', 'b'],
        },
        {
          description: 'Shuttles',
          quantity: 2,
          unit_price: 25000,
          discount_amount: 0,
          participant_ids: ['a', 'b'],
        },
      ]),
      150000,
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

  test('createLineItemFromResponse falls back to custom mode for uneven splits', () => {
    assert.deepEqual(
      createLineItemFromResponse({
        description: 'Snacks',
        quantity: 1,
        unit_price: 120000,
        discount_amount: 20000,
        amount: 100000,
        cash_out_id: 'cash-out-1',
        created_at: '2026-04-16T00:00:00Z',
        id: 'line-1',
        sort_order: 0,
        splits: [
          {
            id: 'split-1',
            cash_out_line_item_id: 'line-1',
            member_id: 'a',
            share_amount: 20000,
            created_at: '2026-04-16T00:00:00Z',
          },
          {
            id: 'split-2',
            cash_out_line_item_id: 'line-1',
            member_id: 'b',
            share_amount: 40000,
            created_at: '2026-04-16T00:00:00Z',
          },
          {
            id: 'split-3',
            cash_out_line_item_id: 'line-1',
            member_id: 'c',
            share_amount: 60000,
            created_at: '2026-04-16T00:00:00Z',
          },
        ],
      }),
      {
        description: 'Snacks',
        quantity: 1,
        unit_price: 120000,
        discount_amount: 20000,
        split_type: 'custom',
        participant_ids: ['a', 'b', 'c'],
        custom_amounts: {
          a: 20000,
          b: 40000,
          c: 60000,
        },
      },
    )
  })

  test('buildLineItemSubmission keeps percentage config for selected members', () => {
    assert.deepEqual(
      buildLineItemSubmission({
        description: 'Court',
        quantity: 1,
        unit_price: 300000,
        discount_amount: 10000,
        split_type: 'percentage',
        participant_ids: ['a', 'b', 'c'],
        percentages: {
          a: 50,
          b: 30,
          c: 20,
          ignored: 5,
        },
      }),
      {
        description: 'Court',
        quantity: 1,
        unit_price: 300000,
        discount_amount: 10000,
        split_type: 'percentage',
        participant_ids: ['a', 'b', 'c'],
        percentages: {
          a: 50,
          b: 30,
          c: 20,
        },
      },
    )
  })

  test('lineItemSubtotal rounds half-up like the backend Decimal result', () => {
    assert.equal(lineItemSubtotal(1.005, 100), 101)
    assert.equal(lineItemSubtotal(1.5, 10000), 15000)
    assert.equal(lineItemSubtotal(0.5, 3), 2)
  })

  test('calculateLineItemsTotal rounds fractional line subtotals to VND', () => {
    assert.equal(
      calculateLineItemsTotal([
        { description: 'Shuttles', quantity: 1.5, unit_price: 10000, participant_ids: ['a'] },
        { description: 'Half', quantity: 0.5, unit_price: 3, participant_ids: ['a'] },
      ]),
      15002,
    )
  })
})
