import type { RecurringCashOutLineItemResponse } from '@/components/finance/types/recurring'
import type {
  CashOutLineItemCreate,
  CashOutLineItemResponse,
  CashOutMemberShareResponse,
  CashOutResponse,
  SplitType,
 } from '@/components/cash-out/types/cash-out'

const QUANTITY_SCALE = 1000

const MAX_TOTAL_SLOTS = 1000

/**
 * Coerces a raw slot count to the backend's accepted range: a whole number
 * between 1 and 1000. Missing or unusable values fall back to one slot.
 */
export function normalizeSlotCount(count: number | undefined): number {
  if (count === undefined || !Number.isFinite(count)) {
    return 1
  }

  return Math.min(MAX_TOTAL_SLOTS, Math.max(1, Math.floor(count)))
}

/**
 * Splits `total` VND across participants by slot weight.
 *
 * Mirrors the backend's weighted largest-remainder allocation: each
 * participant receives `floor(total * slots / totalSlots)`, then the leftover
 * units go to the largest remainders, ties keeping participant order. With no
 * slot map — or every slot set to 1 — this is exactly the historical equal
 * split (`total // n` plus one unit to the first participants).
 */
export function allocateSlots(
  total: number,
  participantIds: string[],
  slots?: Record<string, number>,
): Record<string, number> {
  const ids = Array.from(new Set(participantIds))
  if (ids.length === 0) {
    return {}
  }

  const amount = Number.isFinite(total) && total > 0 ? Math.trunc(total) : 0
  const weights = ids.map((participantId) => normalizeSlotCount(slots?.[participantId]))
  const totalWeight = weights.reduce((sum, weight) => sum + weight, 0)
  const shares = weights.map((weight) => Math.floor((amount * weight) / totalWeight))
  const remainders = weights.map((weight) => (amount * weight) % totalWeight)
  let leftover = amount - shares.reduce((sum, share) => sum + share, 0)

  const order = ids
    .map((_, index) => index)
    .sort((left, right) => remainders[right] - remainders[left] || left - right)

  for (const index of order) {
    if (leftover <= 0) {
      break
    }
    shares[index] += 1
    leftover -= 1
  }

  return Object.fromEntries(ids.map((participantId, index) => [participantId, shares[index]]))
}

/**
 * Quantity × unit price, rounded half-up to whole VND.
 *
 * Quantities carry at most three decimals. Scaling to integer thousandths
 * first avoids the `1.005 * 100 = 100.49999…` trap, so the browser's total
 * matches the backend's Decimal ROUND_HALF_UP result.
 */
export function lineItemSubtotal(quantity: number, unitPrice: number): number {
  const thousandths = Math.round(quantity * QUANTITY_SCALE)
  return Math.round((thousandths * unitPrice) / QUANTITY_SCALE)
}

export function hasAtMostThreeDecimals(quantity: number): boolean {
  const scaled = quantity * QUANTITY_SCALE
  return Math.abs(scaled - Math.round(scaled)) < 1e-6
}

export function createEmptyLineItem(defaultParticipantIds: string[] = []): CashOutLineItemCreate {
  return {
    description: '',
    quantity: 1,
    unit_price: 0,
    discount_amount: 0,
    split_type: 'equal',
    participant_ids: [...defaultParticipantIds],
  }
}

export function createLineItemFromResponse(
  lineItem: CashOutLineItemResponse,
): CashOutLineItemCreate {
  const participant_ids = getLineItemParticipantIds(lineItem)
  const raw_custom_amounts = Object.fromEntries(
    lineItem.splits.map((split) => [split.member_id, split.share_amount]),
  )
  const subtotal = lineItemSubtotal(lineItem.quantity, lineItem.unit_price)
  const raw_slot_counts = Object.fromEntries(
    lineItem.splits.map((split) => [split.member_id, split.slot_count ?? 1]),
  )
  const split_type = inferSplitTypeFromResponse(lineItem.splits, raw_slot_counts)
  const custom_amounts =
    split_type === 'custom'
      ? grossUpParticipantValues(participant_ids, raw_custom_amounts, subtotal)
      : raw_custom_amounts
  const participant_slots =
    split_type === 'equal'
      ? pickNonUnitSlots(participant_ids, raw_slot_counts)
      : undefined

  return {
    description: lineItem.description,
    quantity: lineItem.quantity,
    unit_price: lineItem.unit_price,
    discount_amount: lineItem.discount_amount,
    split_type,
    participant_ids,
    ...(split_type === 'custom' ? { custom_amounts } : {}),
    ...(participant_slots ? { participant_slots } : {}),
  }
}

export function createLineItemFromRecurring(
  lineItem: RecurringCashOutLineItemResponse,
): CashOutLineItemCreate {
  return {
    description: lineItem.description,
    quantity: lineItem.quantity,
    unit_price: lineItem.unit_price,
    discount_amount: lineItem.discount_amount ?? 0,
    split_type: lineItem.split_type,
    participant_ids: lineItem.participant_ids,
    custom_amounts: lineItem.custom_amounts,
    percentages: lineItem.percentages,
    ...(lineItem.participant_slots
      ? { participant_slots: lineItem.participant_slots }
      : {}),
  }
}

export function buildLineItemSubmission(
  lineItem: CashOutLineItemCreate,
): CashOutLineItemCreate {
  const participant_ids = Array.from(new Set(lineItem.participant_ids))
  const payload: CashOutLineItemCreate = {
    description: lineItem.description,
    quantity: lineItem.quantity,
    unit_price: lineItem.unit_price,
    discount_amount: lineItem.discount_amount ?? 0,
    split_type: lineItem.split_type,
    participant_ids,
  }

  if (lineItem.split_type === 'custom') {
    payload.custom_amounts = pickParticipantValues(participant_ids, lineItem.custom_amounts)
  }

  if (lineItem.split_type === 'percentage') {
    payload.percentages = pickParticipantValues(participant_ids, lineItem.percentages)
  }

  if (lineItem.split_type === 'equal') {
    const participant_slots = pickNonUnitSlots(participant_ids, lineItem.participant_slots)
    if (participant_slots) {
      payload.participant_slots = participant_slots
    }
  }

  return payload
}

export function getLineItemValidationError(
  lineItem: CashOutLineItemCreate,
): string | null {
  if (!lineItem.description.trim()) {
    return 'Each line item needs a description'
  }

  if (lineItem.quantity <= 0 || lineItem.unit_price <= 0) {
    return 'Each line item needs a quantity and unit price greater than zero'
  }

  if (!hasAtMostThreeDecimals(lineItem.quantity)) {
    return 'Quantity supports at most 3 decimal places'
  }

  if (lineItem.participant_ids.length === 0) {
    return 'Each line item must have at least one participant'
  }

  const participantSlotsError = getParticipantSlotsError(lineItem)
  if (participantSlotsError) {
    return participantSlotsError
  }

  if (lineItem.split_type === 'custom') {
    const total = sumParticipantValues(lineItem.participant_ids, lineItem.custom_amounts)
    if (total !== lineItemSubtotal(lineItem.quantity, lineItem.unit_price)) {
      return 'Custom split amounts must equal the line total'
    }
  }

  if (lineItem.split_type === 'percentage') {
    const total = sumParticipantValues(lineItem.participant_ids, lineItem.percentages)
    if (total !== 100) {
      return 'Percentages must add up to 100'
    }
  }

  return null
}

export function calculateLineItemsTotal<
  T extends { quantity: number; unit_price: number; discount_amount?: number }
>(items: T[]): number {
  return items.reduce(
    (sum, item) =>
      sum + lineItemSubtotal(item.quantity, item.unit_price) - (item.discount_amount ?? 0),
    0,
  )
}

export function getCashOutMemberShares(
  cashOut: Pick<CashOutResponse, 'id' | 'line_items'>,
): CashOutMemberShareResponse[] {
  const shares = new Map<string, number>()

  for (const lineItem of cashOut.line_items) {
    for (const split of lineItem.splits) {
      shares.set(split.member_id, (shares.get(split.member_id) ?? 0) + split.share_amount)
    }
  }

  return Array.from(shares.entries())
    .map(([member_id, share_amount]) => ({
      cash_out_id: cashOut.id,
      member_id,
      share_amount,
    }))
    .sort((left, right) => right.share_amount - left.share_amount)
}

export interface MemberSlotSummary {
  /** Share units this member holds across every line. */
  slots: number
  /** Lines the member participates in; one slot each is the baseline. */
  lines: number
}

/** Slot units per member, so a weighted share can explain itself. */
export function getCashOutMemberSlots(
  cashOut: Pick<CashOutResponse, 'line_items'>,
): Map<string, MemberSlotSummary> {
  const totals = new Map<string, MemberSlotSummary>()

  for (const lineItem of cashOut.line_items) {
    for (const split of lineItem.splits) {
      const entry = totals.get(split.member_id) ?? { slots: 0, lines: 0 }
      entry.slots += split.slot_count ?? 1
      entry.lines += 1
      totals.set(split.member_id, entry)
    }
  }

  return totals
}

/** A member holds extra slots when their total exceeds one per line. */
export function hasExtraSlots(summary: MemberSlotSummary | undefined): boolean {
  return summary != null && summary.slots > summary.lines
}

export function getLineItemParticipantIds(
  lineItem: Pick<CashOutLineItemResponse, 'splits'>,
): string[] {
  return Array.from(new Set(lineItem.splits.map((split) => split.member_id)))
}

function inferSplitType(shares: number[]): SplitType {
  if (shares.length <= 1) {
    return 'equal'
  }

  const min = Math.min(...shares)
  const max = Math.max(...shares)

  return max - min <= 1 ? 'equal' : 'custom'
}

/**
 * Equal splits may now produce uneven shares because a member can hold
 * several slots. Slots are only accepted on equal splits, so a stored
 * `slot_count` above one proves the split mode regardless of discounts;
 * otherwise fall back to the historical share-shape inference.
 */
function inferSplitTypeFromResponse(
  splits: CashOutLineItemResponse['splits'],
  slotCounts: Record<string, number>,
): SplitType {
  const hasExtraSlots = Object.values(slotCounts).some(
    (count) => normalizeSlotCount(count) !== 1,
  )

  if (hasExtraSlots) {
    return 'equal'
  }

  return inferSplitType(splits.map((split) => split.share_amount))
}

/**
 * Keeps only the slot entries that differ from the default single slot, so an
 * all-default map never leaks into a payload or the form state.
 */
function pickNonUnitSlots(
  participantIds: string[],
  slotCounts: Record<string, number> | undefined,
): Record<string, number> | undefined {
  const slots = Object.fromEntries(
    participantIds
      .map((participantId) => [
        participantId,
        normalizeSlotCount(slotCounts?.[participantId]),
      ] as const)
      .filter(([, count]) => count !== 1),
  )

  return Object.keys(slots).length > 0 ? slots : undefined
}

function getParticipantSlotsError(lineItem: CashOutLineItemCreate): string | null {
  const slots = lineItem.participant_slots
  if (!slots) {
    return null
  }

  if (lineItem.split_type !== 'equal') {
    return 'Slots are only supported for equal splits'
  }

  const participants = new Set(lineItem.participant_ids)
  let totalSlots = 0

  for (const [memberId, count] of Object.entries(slots)) {
    if (!participants.has(memberId)) {
      return 'Slots can only be set for line item participants'
    }

    if (!Number.isInteger(count) || count < 1 || count > MAX_TOTAL_SLOTS) {
      return 'Slot counts must be whole numbers between 1 and 1000'
    }

    totalSlots += count
  }

  // Participants omitted from the map still take their default one slot.
  totalSlots += Math.max(0, participants.size - Object.keys(slots).length)

  if (totalSlots > MAX_TOTAL_SLOTS) {
    return `Total slots cannot exceed ${MAX_TOTAL_SLOTS}`
  }

  return null
}

function pickParticipantValues(
  participantIds: string[],
  values: Record<string, number> | undefined,
): Record<string, number> {
  return Object.fromEntries(
    participantIds.map((participantId) => [participantId, values?.[participantId] ?? 0]),
  )
}

function sumParticipantValues(
  participantIds: string[],
  values: Record<string, number> | undefined,
): number {
  return participantIds.reduce((sum, participantId) => sum + (values?.[participantId] ?? 0), 0)
}

function grossUpParticipantValues(
  participantIds: string[],
  values: Record<string, number>,
  targetTotal: number,
): Record<string, number> {
  const currentTotal = sumParticipantValues(participantIds, values)
  const adjustment = targetTotal - currentTotal
  if (adjustment <= 0 || participantIds.length === 0) {
    return values
  }

  const nextValues = { ...values }
  const baseTotal = currentTotal || participantIds.length
  let assigned = 0

  for (const participantId of participantIds) {
    const weight = currentTotal === 0 ? 1 : (values[participantId] ?? 0)
    const amount = Math.floor((weight * adjustment) / baseTotal)
    nextValues[participantId] = (nextValues[participantId] ?? 0) + amount
    assigned += amount
  }

  let remainder = adjustment - assigned
  for (const participantId of participantIds) {
    if (remainder <= 0) {
      break
    }
    nextValues[participantId] = (nextValues[participantId] ?? 0) + 1
    remainder -= 1
  }

  return nextValues
}
