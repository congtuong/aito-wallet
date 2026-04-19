import type { TransferResponse } from './types'

export function getPendingBankSettlementTransfers(
  transfers: TransferResponse[],
  currentMemberId: string | null | undefined,
): TransferResponse[] {
  if (!currentMemberId) {
    return []
  }

  return transfers.filter(
    (transfer) =>
      (transfer.from_member_id === currentMemberId &&
        transfer.status === 'pending' &&
        transfer.settlement_method === 'bank_transfer') ||
      (transfer.to_member_id === currentMemberId && transfer.status === 'progressing'),
  )
}
