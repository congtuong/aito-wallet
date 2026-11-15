import type {
  CashOutLineItemCreate,
  CashOutLineItemResponse,
  CashOutMemberShareResponse,
  CashOutResponse,
  SplitType,
 } from '@/components/cash-out/types/cash-out'

const QUANTITY_SCALE = 1000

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
  const split_type = inferSplitType(lineItem.splits.map((split) => split.share_amount))
  const custom_amounts =
    split_type === 'custom'
      ? grossUpParticipantValues(
          participant_ids,
          raw_custom_amounts,
          lineItemSubtotal(lineItem.quantity, lineItem.unit_price),
        )
      : raw_custom_amounts

  return {
    description: lineItem.description,
    quantity: lineItem.quantity,
    unit_price: lineItem.unit_price,
    discount_amount: lineItem.discount_amount,
    split_type,
    participant_ids,
    ...(split_type === 'custom' ? { custom_amounts } : {}),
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
