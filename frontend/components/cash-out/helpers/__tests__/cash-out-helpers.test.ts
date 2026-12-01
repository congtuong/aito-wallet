import assert from 'node:assert/strict'
import { describe, test } from 'node:test'

import type {
  CashOutLineItemCreate,
  CashOutLineSplitResponse,
} from '@/components/cash-out/types/cash-out'

import {
  allocateSlots,
  buildLineItemSubmission,
  calculateLineItemsTotal,
  createEmptyLineItem,
  lineItemSubtotal,
  createLineItemFromRecurring,
  createLineItemFromResponse,
  getCashOutMemberShares,
  getCashOutMemberSlots,
  getLineItemParticipantIds,
  hasExtraSlots,
  getLineItemValidationError,
} from '../cash-out-helpers'
import {
  toggleLineItemParticipant,
  updateLineItemSlotCount,
  updateLineItemSplitType,
} from '../../../forms/parts/line-items-updates'

function makeSplits(
  entries: Array<[memberId: string, shareAmount: number, slotCount?: number]>,
): CashOutLineSplitResponse[] {
  return entries.map(([memberId, shareAmount, slotCount = 1], index) => ({
    id: `split-${index}`,
    cash_out_line_item_id: 'line-1',
    member_id: memberId,
    share_amount: shareAmount,
    slot_count: slotCount,
    created_at: '2026-04-16T00:00:00Z',
  }))
}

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
            splits: makeSplits([
              ['a', 100000, 1],
              ['b', 100000, 1],
              ['c', 100000, 1],
            ]),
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
            splits: makeSplits([
              ['a', 25000, 1],
              ['b', 25000, 1],
            ]),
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
        splits: makeSplits([
          ['a', 100000, 2],
          ['a', 50000, 1],
          ['b', 50000, 1],
        ]),
      }),
      ['a', 'b'],
    )
  })

  test('getCashOutMemberSlots counts extra share units per member', () => {
    const slots = getCashOutMemberSlots({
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
          splits: makeSplits([
            ['a', 150000, 2],
            ['b', 150000, 1],
          ]),
        },
        {
          id: 'line-2',
          cash_out_id: 'cash-out-1',
          description: 'Shuttles',
          quantity: 1,
          unit_price: 60000,
          amount: 60000,
          sort_order: 1,
          created_at: '2026-04-16T00:00:00Z',
          splits: makeSplits([
            ['a', 30000, 1],
            ['b', 30000, 1],
          ]),
        },
      ],
    })

    assert.deepEqual(slots.get('a'), { slots: 3, lines: 2 })
    assert.deepEqual(slots.get('b'), { slots: 2, lines: 2 })
    assert.equal(hasExtraSlots(slots.get('a')), true)
    assert.equal(hasExtraSlots(slots.get('b')), false)
    assert.equal(hasExtraSlots(undefined), false)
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
        splits: makeSplits([
          ['a', 20000, 1],
          ['b', 40000, 1],
          ['c', 60000, 1],
        ]),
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

  test('createLineItemFromRecurring keeps participant slots', () => {
    const item = createLineItemFromRecurring({
      description: 'Court',
      quantity: 1,
      unit_price: 300000,
      amount: 300000,
      discount_amount: 0,
      split_type: 'equal',
      participant_ids: ['a', 'b', 'c'],
      participant_slots: { a: 2, b: 1, c: 1 },
    })
    assert.deepEqual(item.participant_slots, { a: 2, b: 1, c: 1 })
  })

  test('createLineItemFromRecurring handles null slots from legacy rows', () => {
    const item = createLineItemFromRecurring({
      description: 'Court',
      quantity: 1,
      unit_price: 300000,
      amount: 300000,
      discount_amount: 0,
      split_type: 'equal',
      participant_ids: ['a', 'b'],
      participant_slots: null,
    })
    assert.equal(item.participant_slots, undefined)
    assert.equal(getLineItemValidationError(item), null)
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

describe('allocateSlots', () => {
  test('matches the historical equal split when every participant has one slot', () => {
    for (const total of [0, 1, 2, 7, 10, 100, 350000, 999983]) {
      for (let participantCount = 1; participantCount <= 7; participantCount += 1) {
        const participantIds = Array.from(
          { length: participantCount },
          (_, index) => `p${index}`,
        )
        const share = Math.floor(total / participantCount)
        const remainder = total % participantCount
        const expected = Object.fromEntries(
          participantIds.map((id, index) => [id, share + (index < remainder ? 1 : 0)]),
        )

        assert.deepEqual(allocateSlots(total, participantIds), expected)
        assert.deepEqual(
          allocateSlots(
            total,
            participantIds,
            Object.fromEntries(participantIds.map((id) => [id, 1])),
          ),
          expected,
        )
      }
    }
  })

  test('deduplicates participant ids before allocating', () => {
    assert.deepEqual(allocateSlots(10, ['a', 'a', 'b']), { a: 5, b: 5 })
    assert.deepEqual(allocateSlots(100, []), {})
  })

  test('gives a two-slot member double weight in an 11-slot line', () => {
    const participantIds = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j']
    const shares = allocateSlots(110000, participantIds, { a: 2 })

    assert.deepEqual(shares, {
      a: 20000,
      b: 10000,
      c: 10000,
      d: 10000,
      e: 10000,
      f: 10000,
      g: 10000,
      h: 10000,
      i: 10000,
      j: 10000,
    })
    assert.equal(
      Object.values(shares).reduce((sum, share) => sum + share, 0),
      110000,
    )
  })

  test('hands leftover VND to the largest remainders, ties in participant order', () => {
    assert.deepEqual(allocateSlots(101, ['a', 'b', 'c'], { a: 2, b: 1, c: 1 }), {
      a: 51,
      b: 25,
      c: 25,
    })
    assert.deepEqual(allocateSlots(9, ['a', 'b', 'c'], { a: 2, b: 2, c: 1 }), {
      a: 4,
      b: 3,
      c: 2,
    })
  })

  test('puts the 11-slot remainder on the largest fractional shares', () => {
    const participantIds = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j']
    const shares = allocateSlots(100000, participantIds, { a: 2 })

    assert.deepEqual(shares, {
      a: 18181,
      b: 9091,
      c: 9091,
      d: 9091,
      e: 9091,
      f: 9091,
      g: 9091,
      h: 9091,
      i: 9091,
      j: 9091,
    })
    assert.equal(
      Object.values(shares).reduce((sum, share) => sum + share, 0),
      100000,
    )
  })

  test('always sums to the total and never goes negative', () => {
    const shares = allocateSlots(987654, ['a', 'b', 'c', 'd'], {
      a: 3,
      b: 2,
      c: 7,
      d: 1,
    })

    assert.equal(
      Object.values(shares).reduce((sum, share) => sum + share, 0),
      987654,
    )
    assert.ok(Object.values(shares).every((share) => share >= 0))
  })
})

describe('line item slot round-trip', () => {
  const baseResponse = {
    cash_out_id: 'cash-out-1',
    created_at: '2026-04-16T00:00:00Z',
    id: 'line-1',
    sort_order: 0,
  }

  test('createLineItemFromResponse keeps slot counts of an equal split', () => {
    const created = createLineItemFromResponse({
      ...baseResponse,
      description: 'Court',
      quantity: 1,
      unit_price: 100,
      discount_amount: 0,
      amount: 100,
      splits: makeSplits([
        ['a', 67, 2],
        ['b', 33, 1],
      ]),
    })

    assert.deepEqual(created, {
      description: 'Court',
      quantity: 1,
      unit_price: 100,
      discount_amount: 0,
      split_type: 'equal',
      participant_ids: ['a', 'b'],
      participant_slots: { a: 2 },
    })
    assert.deepEqual(buildLineItemSubmission(created), created)
  })

  test('omits slots when every share is a single slot', () => {
    const created = createLineItemFromResponse({
      ...baseResponse,
      description: 'Court',
      quantity: 1,
      unit_price: 100000,
      discount_amount: 0,
      amount: 100000,
      splits: makeSplits([
        ['a', 50000, 1],
        ['b', 50000, 1],
      ]),
    })

    assert.equal(created.split_type, 'equal')
    assert.equal('participant_slots' in created, false)

    const submission = buildLineItemSubmission(created)
    assert.equal('participant_slots' in submission, false)
  })

  test('treats any slot count above one as an equal split even with discounts', () => {
    const created = createLineItemFromResponse({
      ...baseResponse,
      description: 'Court',
      quantity: 1,
      unit_price: 120000,
      discount_amount: 20000,
      amount: 100000,
      splits: makeSplits([
        ['a', 66667, 2],
        ['b', 33333, 1],
      ]),
    })

    assert.equal(created.split_type, 'equal')
    assert.deepEqual(created.participant_slots, { a: 2 })
    assert.equal('custom_amounts' in created, false)
  })

  test('buildLineItemSubmission drops non-participant and default slot entries', () => {
    const submission = buildLineItemSubmission({
      description: 'Court',
      quantity: 1,
      unit_price: 100000,
      discount_amount: 0,
      split_type: 'equal',
      participant_ids: ['a', 'b'],
      participant_slots: { a: 2, b: 1, ignored: 5 },
    })

    assert.deepEqual(submission.participant_slots, { a: 2 })
  })

  test('buildLineItemSubmission omits slots for non-equal splits', () => {
    const submission = buildLineItemSubmission({
      description: 'Court',
      quantity: 1,
      unit_price: 100000,
      discount_amount: 0,
      split_type: 'custom',
      participant_ids: ['a', 'b'],
      custom_amounts: { a: 60000, b: 40000 },
      participant_slots: { a: 2 },
    })

    assert.equal('participant_slots' in submission, false)
  })
})

describe('getLineItemValidationError slots', () => {
  const baseLineItem: CashOutLineItemCreate = {
    description: 'Court',
    quantity: 1,
    unit_price: 100000,
    discount_amount: 0,
    split_type: 'equal',
    participant_ids: ['a', 'b'],
  }

  test('accepts valid slot maps and the default one-slot map', () => {
    assert.equal(
      getLineItemValidationError({ ...baseLineItem, participant_slots: { a: 2 } }),
      null,
    )
    assert.equal(
      getLineItemValidationError({ ...baseLineItem, participant_slots: { a: 1, b: 1 } }),
      null,
    )
    assert.equal(
      getLineItemValidationError({ ...baseLineItem, participant_slots: { a: 999 } }),
      null,
    )
    // b still defaults to one slot, so 1000 + 1 is over the cap.
    assert.equal(
      getLineItemValidationError({ ...baseLineItem, participant_slots: { a: 1000 } }),
      'Total slots cannot exceed 1000',
    )
  })

  test('rejects slots on a non-equal split', () => {
    assert.equal(
      getLineItemValidationError({
        ...baseLineItem,
        split_type: 'custom',
        custom_amounts: { a: 60000, b: 40000 },
        participant_slots: { a: 2 },
      }),
      'Slots are only supported for equal splits',
    )
  })

  test('rejects slot entries for non-participants', () => {
    assert.equal(
      getLineItemValidationError({ ...baseLineItem, participant_slots: { c: 2 } }),
      'Slots can only be set for line item participants',
    )
  })

  test('rejects slot counts outside 1..1000', () => {
    const expected = 'Slot counts must be whole numbers between 1 and 1000'

    assert.equal(
      getLineItemValidationError({ ...baseLineItem, participant_slots: { a: 0 } }),
      expected,
    )
    assert.equal(
      getLineItemValidationError({ ...baseLineItem, participant_slots: { a: 2.5 } }),
      expected,
    )
    assert.equal(
      getLineItemValidationError({ ...baseLineItem, participant_slots: { a: 1001 } }),
      expected,
    )
  })

  test('rejects slot maps whose total exceeds 1000', () => {
    assert.equal(
      getLineItemValidationError({ ...baseLineItem, participant_slots: { a: 1000, b: 1 } }),
      'Total slots cannot exceed 1000',
    )
  })
})

describe('line item slot state', () => {
  const withSlots = (): CashOutLineItemCreate[] => [
    {
      ...createEmptyLineItem(['a', 'b']),
      participant_slots: { a: 2, b: 3 },
    },
  ]

  test('updateLineItemSlotCount writes a whole slot count within range', () => {
    const updated = updateLineItemSlotCount(withSlots(), 0, 'a', 4)
    assert.deepEqual(updated[0].participant_slots, { a: 4, b: 3 })

    assert.equal(
      updateLineItemSlotCount(withSlots(), 0, 'a', 0)[0].participant_slots?.a,
      1,
    )
    assert.equal(
      updateLineItemSlotCount(withSlots(), 0, 'a', 2.7)[0].participant_slots?.a,
      2,
    )
    assert.equal(
      updateLineItemSlotCount(withSlots(), 0, 'a', 5000)[0].participant_slots?.a,
      1000,
    )
  })

  test('switching split type away from equal clears participant slots', () => {
    assert.equal(updateLineItemSplitType(withSlots(), 0, 'custom')[0].participant_slots, undefined)
    assert.equal(
      updateLineItemSplitType(withSlots(), 0, 'percentage')[0].participant_slots,
      undefined,
    )
    assert.deepEqual(updateLineItemSplitType(withSlots(), 0, 'equal')[0].participant_slots, {
      a: 2,
      b: 3,
    })
  })

  test('toggling a participant off clears its slot entry', () => {
    const withoutA = toggleLineItemParticipant(withSlots(), 0, 'a')[0]
    assert.deepEqual(withoutA.participant_ids, ['b'])
    assert.deepEqual(withoutA.participant_slots, { b: 3 })

    const empty = toggleLineItemParticipant([withoutA], 0, 'b')[0]
    assert.equal(empty.participant_slots, undefined)
  })

  test('toggling a participant on keeps the existing slot map', () => {
    const withC = toggleLineItemParticipant(withSlots(), 0, 'c')[0]
    assert.deepEqual(withC.participant_ids, ['a', 'b', 'c'])
    assert.deepEqual(withC.participant_slots, { a: 2, b: 3 })
  })

  test('toggling off a participant without a slot entry keeps the rest', () => {
    const item: CashOutLineItemCreate = {
      ...createEmptyLineItem(['a', 'b']),
      participant_slots: { b: 3 },
    }
    const next = toggleLineItemParticipant([item], 0, 'a')[0]

    assert.deepEqual(next.participant_ids, ['b'])
    assert.deepEqual(next.participant_slots, { b: 3 })
  })
})
