import type {
  CashOutLineItemCreate,
  CashOutLineItemResponse,
  CashOutMemberShareResponse,
  CashOutResponse,
} from './types'

export function createEmptyLineItem(defaultParticipantIds: string[] = []): CashOutLineItemCreate {
  return {
    description: '',
    quantity: 1,
    unit_price: 0,
    participant_ids: [...defaultParticipantIds],
  }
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
