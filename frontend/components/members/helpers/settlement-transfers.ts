import type {  TransferResponse  } from '@/components/transactions/types/transfer'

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

export interface MemberBalance {
  id: string
  name: string
  // Positive = others owe them. Negative = they owe others.
  netPosition: number
}

export interface SuggestedPayment {
  fromId: string
  fromName: string
  toId: string
  toName: string
  amount: number
}

// Greedy settlement: match largest debtor to largest creditor until both sides are zero.
// Minimizes total number of transfers compared to naive per-pair payments.
export function computeSuggestedPayments(
  balances: MemberBalance[],
): SuggestedPayment[] {
  const debtors = balances
    .filter((b) => b.netPosition < 0)
    .map((b) => ({ ...b, remaining: -b.netPosition }))
    .sort((a, b) => b.remaining - a.remaining)
  const creditors = balances
    .filter((b) => b.netPosition > 0)
    .map((b) => ({ ...b, remaining: b.netPosition }))
    .sort((a, b) => b.remaining - a.remaining)

  const payments: SuggestedPayment[] = []
  let i = 0
  let j = 0
  while (i < debtors.length && j < creditors.length) {
    const pay = Math.min(debtors[i].remaining, creditors[j].remaining)
    if (pay > 0) {
      payments.push({
        fromId: debtors[i].id,
        fromName: debtors[i].name,
        toId: creditors[j].id,
        toName: creditors[j].name,
        amount: pay,
      })
    }
    debtors[i].remaining -= pay
    creditors[j].remaining -= pay
    if (debtors[i].remaining === 0) i++
    if (creditors[j].remaining === 0) j++
  }
  return payments
}
