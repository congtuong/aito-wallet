import type { TransferResponse } from "@/components/transactions/types/transfer";
import type { NetDebtPair } from "@/components/members/types/settlement";

const OPEN_STATUS: Record<string, true> = {
  pending: true,
  progressing: true,
  partially_paid: true,
};

export interface DebtItem {
  transferId: string;
  /** Expense to open on tap; null for a transfer without an invoice. */
  cashOutId: string | null;
  title: string;
  amount: number;
}

export interface PairBreakdown {
  /** Transfers that make up the payer's side of the pair. */
  debt: DebtItem[];
  /** Reverse transfers that reduce the net. */
  offsets: DebtItem[];
}

function toItem(
  transfer: TransferResponse,
  expenseTitles: Record<string, string>,
  fallbackTitle: string,
): DebtItem {
  const cashOutId = transfer.cash_out_id ?? null;
  return {
    transferId: transfer.id,
    cashOutId,
    title:
      (cashOutId ? expenseTitles[cashOutId] : undefined) ??
      transfer.description ??
      fallbackTitle,
    amount: transfer.remaining_amount ?? 0,
  };
}

/**
 * Explain one pairwise net from the open transfers behind it.
 *
 * Completed and cancelled rows are ignored, so an old unpaid invoice stays
 * visible even when newer paid expenses exist. The `offsets` are the reverse
 * transfers between the same pair, the reason the row's net is smaller than
 * either side's gross.
 */
export function buildPairBreakdown(
  pair: Pick<NetDebtPair, "from_member_id" | "to_member_id">,
  transfers: TransferResponse[],
  expenseTitles: Record<string, string>,
  fallbackTitle: string,
): PairBreakdown {
  const open = transfers.filter(
    (transfer) =>
      Boolean(transfer.from_member_id) &&
      OPEN_STATUS[transfer.status] &&
      (transfer.remaining_amount ?? 0) > 0,
  );
  return {
    debt: open
      .filter(
        (transfer) =>
          transfer.from_member_id === pair.from_member_id &&
          transfer.to_member_id === pair.to_member_id,
      )
      .map((transfer) => toItem(transfer, expenseTitles, fallbackTitle)),
    offsets: open
      .filter(
        (transfer) =>
          transfer.from_member_id === pair.to_member_id &&
          transfer.to_member_id === pair.from_member_id,
      )
      .map((transfer) => toItem(transfer, expenseTitles, fallbackTitle)),
  };
}
