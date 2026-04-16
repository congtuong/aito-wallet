import type {
  CashOutLineItemCreate,
  CashOutLineItemResponse,
  CashOutMemberShareResponse,
  CashOutResponse,
  SplitType,
} from './types'

export function createEmptyLineItem(defaultParticipantIds: string[] = []): CashOutLineItemCreate {
  return {
    description: '',
    quantity: 1,
    unit_price: 0,
    split_type: 'equal',
    participant_ids: [...defaultParticipantIds],
  }
}

export function createLineItemFromResponse(
  lineItem: CashOutLineItemResponse,
): CashOutLineItemCreate {
  const participant_ids = getLineItemParticipantIds(lineItem)
  const custom_amounts = Object.fromEntries(
    lineItem.splits.map((split) => [split.member_id, split.share_amount]),
  )
  const split_type = inferSplitType(lineItem.splits.map((split) => split.share_amount))

  return {
    description: lineItem.description,
    quantity: lineItem.quantity,
    unit_price: lineItem.unit_price,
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

  if (lineItem.participant_ids.length === 0) {
    return 'Each line item must have at least one participant'
  }

  if (lineItem.split_type === 'custom') {
    const total = sumParticipantValues(lineItem.participant_ids, lineItem.custom_amounts)
    if (total !== lineItem.quantity * lineItem.unit_price) {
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

export function calculateLineItemsTotal<T extends { quantity: number; unit_price: number }>(
  items: T[],
): number {
  return items.reduce((sum, item) => sum + item.quantity * item.unit_price, 0)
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
