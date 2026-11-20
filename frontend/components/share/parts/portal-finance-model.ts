import type { TransferResponse } from "@/components/transactions/types/transfer";
import type {
  NetDebtPair,
  SettlementBatchResponse,
} from "@/components/members/types/settlement";

/**
 * One counterparty on the member finance page.
 *
 * `amount` is the pairwise *net* the member has to pay (or receive). The
 * transfer-level fields below it only describe how far the payment has got;
 * they are never added to `amount` again.
 */
export interface FinanceRow {
  counterpartyId: string;
  name: string;
  amount: number;
  /** Confirmed money already applied to this pair. */
  paidAmount: number;
  /** What the counterparty reported as sent (progressing transfers only). */
  claimedAmount: number;
  /** Outstanding amount on this pair's transfers. */
  remainingAmount: number;
  /** At least one transfer is confirmed as partially paid. */
  hasPartial: boolean;
  /** Outgoing transfers the member reported as paid (waiting on the receiver). */
  claimedTransferIds: string[];
  /** Incoming transfers waiting for this member to confirm receipt. */
  confirmTransferIds: string[];
  /** Pending settlement request for this pair in the relevant direction. */
  batch: SettlementBatchResponse | null;
}

export interface FinanceModel {
  owe: FinanceRow[];
  receive: FinanceRow[];
}

interface BuildInput {
  memberId: string;
  simplified: NetDebtPair[];
  transfers: TransferResponse[];
  batches: SettlementBatchResponse[];
}

const OPEN_STATUS: Record<string, true> = {
  pending: true,
  progressing: true,
  partially_paid: true,
};

function buildRow(
  input: BuildInput,
  params: {
    direction: "owe" | "receive";
    counterpartyId: string;
    name: string;
    amount: number;
  },
): FinanceRow {
  const { memberId, transfers, batches } = input;
  const fromId = params.direction === "owe" ? memberId : params.counterpartyId;
  const toId = params.direction === "owe" ? params.counterpartyId : memberId;

  const side = transfers.filter(
    (transfer) =>
      transfer.from_member_id === fromId && transfer.to_member_id === toId,
  );
  const batch =
    batches.find(
      (candidate) =>
        candidate.status === "pending" &&
        candidate.from_member_id === fromId &&
        candidate.to_member_id === toId,
    ) ?? null;

  return {
    counterpartyId: params.counterpartyId,
    name: params.name,
    amount: params.amount,
    paidAmount: side.reduce(
      (total, transfer) => total + (transfer.paid_amount ?? 0),
      0,
    ),
    claimedAmount: side
      .filter((transfer) => transfer.status === "progressing")
      .reduce((total, transfer) => total + (transfer.remaining_amount ?? 0), 0),
    remainingAmount: side.reduce(
      (total, transfer) => total + (transfer.remaining_amount ?? 0),
      0,
    ),
    hasPartial: side.some((transfer) => transfer.status === "partially_paid"),
    claimedTransferIds:
      params.direction === "owe"
        ? side
            .filter((transfer) => transfer.status === "progressing")
            .map((transfer) => transfer.id)
        : [],
    confirmTransferIds:
      params.direction === "receive"
        ? side
            .filter((transfer) => transfer.status === "progressing")
            .map((transfer) => transfer.id)
        : [],
    batch,
  };
}

/**
 * Build the two lists the member acts on.
 *
 * Only open, member-to-member transfers count: a top-up / overpayment credit
 * has `from_member_id = null` and is not a person paying the member. Pairs
 * come from `/settlements/simplified`, which is already the net of both
 * directions, so a row never asks the member to pay more than the net.
 */
export function buildFinanceModel(input: BuildInput): FinanceModel {
  const transfers = input.transfers.filter(
    (transfer) => Boolean(transfer.from_member_id) && OPEN_STATUS[transfer.status],
  );

  const withOpenTransfers: BuildInput = { ...input, transfers };
  const owe: FinanceRow[] = [];
  const receive: FinanceRow[] = [];

  for (const pair of input.simplified) {
    if (pair.from_member_id === input.memberId) {
      owe.push(
        buildRow(withOpenTransfers, {
          direction: "owe",
          counterpartyId: pair.to_member_id,
          name: pair.to_member_name,
          amount: pair.net_amount,
        }),
      );
    } else if (pair.to_member_id === input.memberId) {
      receive.push(
        buildRow(withOpenTransfers, {
          direction: "receive",
          counterpartyId: pair.from_member_id,
          name: pair.from_member_name,
          amount: pair.net_amount,
        }),
      );
    }
  }

  const byAmount = (a: FinanceRow, b: FinanceRow) => b.amount - a.amount;
  return { owe: owe.sort(byAmount), receive: receive.sort(byAmount) };
}
