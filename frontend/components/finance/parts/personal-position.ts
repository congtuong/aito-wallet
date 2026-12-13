import type {
  NetDebtPair,
  SettlementBatchResponse,
} from "@/components/members/types/settlement";

export interface PersonalPosition {
  /** Net obligation from member-scoped simplified pairs. */
  youOwe: number;
  /** Net receivable from member-scoped simplified pairs. */
  youAreOwed: number;
  /** Open batches where this member is the debtor. */
  pendingOutgoing: number;
  /** Open participant batches (pending/progressing/partially paid). */
  activeSettlements: number;
}

function isOpenBatch(batch: SettlementBatchResponse): boolean {
  return batch.status !== "paid" && batch.status !== "cancelled";
}

/**
 * The caller's personal money directions.
 *
 * `my_balance` is a signed ledger balance that includes top-up credit, and
 * `my_credit` is `max(my_balance, 0)` — neither is a receivable. Owe/owed must
 * come from the net debt graph (`/settlements/simplified`), filtered to the
 * pairs this member is part of, exactly like the Settle panels.
 */
export function summarizePersonalPosition(
  memberId: string | null,
  pairs: NetDebtPair[],
  batches: SettlementBatchResponse[],
): PersonalPosition {
  if (!memberId) {
    return {
      youOwe: 0,
      youAreOwed: 0,
      pendingOutgoing: 0,
      activeSettlements: 0,
    };
  }

  let youOwe = 0;
  let youAreOwed = 0;
  for (const pair of pairs) {
    if (pair.from_member_id === memberId) youOwe += pair.net_amount;
    if (pair.to_member_id === memberId) youAreOwed += pair.net_amount;
  }

  let pendingOutgoing = 0;
  let activeSettlements = 0;
  for (const batch of batches) {
    if (!isOpenBatch(batch)) continue;
    activeSettlements += 1;
    if (batch.from_member_id === memberId) pendingOutgoing += 1;
  }

  return { youOwe, youAreOwed, pendingOutgoing, activeSettlements };
}
