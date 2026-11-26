// Pure model for the member detail dashboard.
//
// The sheet used to render the first page of the tenant-wide transfer feed
// filtered by member id. That page holds the newest 20 rows of the whole
// tenant, so a member's open transfers were simply not in it once the tenant
// had more activity — the "outstanding transfers" list was empty while the
// member owed money. Everything here works on transfers already scoped to
// the member (server-side `member_id` filter).

import { isStaffRole } from "@/lib/helpers/roles";
import type { DebtPair, TransferInPair } from "@/components/members/types/settlement";
import type { TransferResponse } from "@/components/transactions/types/transfer";

/** Statuses that still represent money in flight. Mirrors the backend's
 *  open set for debt pairs (`pending`, `progressing`, `partially_paid`). */
export const OPEN_TRANSFER_STATUSES = [
  "pending",
  "progressing",
  "partially_paid",
] as const;

export function isOpenTransfer(status: string): boolean {
  return (OPEN_TRANSFER_STATUSES as readonly string[]).includes(status);
}

export interface MonthlyFlowDatum {
  key: string;
  /** New debt the member took on that month (they are the payer). */
  incurred: number;
  /** Debt the member settled that month (completed transfers they paid). */
  paid: number;
}

export interface MonthlyBalanceDatum {
  /** `YYYY-MM` creation month, or `older` for debt raised before the window. */
  key: string;
  /** Still-open amount the member owes, raised in that month. */
  owe: number;
  /** Still-open amount owed to the member, raised in that month. */
  receive: number;
}

export interface OpenDebtGroup {
  counterpartyId: string;
  counterpartyName: string;
  /** `owe` = the member must pay; `receive` = the counterparty must pay. */
  direction: "owe" | "receive";
  total: number;
  paid: number;
  remaining: number;
  transfers: TransferInPair[];
}

/** Just enough of the caller to decide who may act as the creditor. */
export interface ViewerIdentity {
  id: string;
  role: string;
}

export interface OpenDebtTotals {
  owe: number;
  receive: number;
  net: number;
  openCount: number;
  /** Open transfers where the member must pay. */
  oweCount: number;
  /** Open transfers the member is owed. */
  receiveCount: number;
  /** `progressing` transfers the counterparty has not confirmed yet. */
  awaitingCount: number;
}

/** `YYYY-MM` bucket key — one format shared by the builder and the lookup. */
function monthKey(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  return `${date.getFullYear()}-${month}`;
}

/** Short month label for a bucket key, e.g. `2026-05` → "thg 5". */
export function formatMonthLabel(key: string, intlLocale: string): string {
  return new Intl.DateTimeFormat(intlLocale, { month: "short" }).format(
    new Date(`${key}-01T00:00:00`),
  );
}

/**
 * The last `months` calendar months, oldest first, ending with the current
 * month. Labels are the UI's job — this keeps the model free of locale.
 */
export function recentMonths(
  months: number,
  now: Date = new Date(),
): { key: string; start: Date; end: Date }[] {
  const current = new Date(now.getFullYear(), now.getMonth(), 1);
  return Array.from({ length: months }, (_, index) => {
    const start = new Date(
      current.getFullYear(),
      current.getMonth() - (months - 1 - index),
      1,
    );
    const end = new Date(start.getFullYear(), start.getMonth() + 1, 1);
    return { key: monthKey(start), start, end };
  });
}

/**
 * Monthly cash flow for one member: what they took on (payer side) and what
 * they settled (completed payer-side transfers, bucketed by the month the
 * settlement landed).
 */
export function buildMonthlyFlow(
  transfers: TransferResponse[],
  memberId: string,
  months: number = 6,
  now: Date = new Date(),
): MonthlyFlowDatum[] {
  const buckets = recentMonths(months, now).map((m) => ({
    key: m.key,
    incurred: 0,
    paid: 0,
    start: m.start,
    end: m.end,
  }));

  const monthIndex = new Map(buckets.map((b, i) => [b.key, i]));

  for (const transfer of transfers) {
    if (transfer.from_member_id !== memberId) continue; // payer side only

    const created = transfer.created_at ? new Date(transfer.created_at) : null;
    if (created && !Number.isNaN(created.getTime())) {
      const index = monthIndex.get(monthKey(created));
      if (index !== undefined) buckets[index].incurred += transfer.amount;
    }

    if (transfer.status === "completed") {
      const settled = transfer.completed_at
        ? new Date(transfer.completed_at)
        : created;
      if (settled && !Number.isNaN(settled.getTime())) {
        const index = monthIndex.get(monthKey(settled));
        if (index !== undefined) buckets[index].paid += transfer.amount;
      }
    }
  }

  return buckets.map(({ key, incurred, paid }) => ({
    key,
    incurred,
    paid,
  }));
}

/** Bucket key for open debt older than the chart window. */
export const OUTSTANDING_OLDER_KEY = "older";

/**
 * Today's outstanding debt grouped by the month it was taken on.
 *
 * This is deliberately **not** a historical balance line. `paid_amount` has
 * no dated event per transfer (partial payments land through settlement
 * batches), so a past month-end balance cannot be reconstructed without
 * inventing payment dates. What is knowable today: each open transfer's
 * remaining amount and when it was raised. A debt raised in April and settled
 * in June therefore appears in neither month — it is no longer outstanding —
 * while an open April debt sits in the April bucket only, not carried forward.
 */
export function buildOutstandingAge(
  transfers: TransferResponse[],
  memberId: string,
  months: number = 6,
  now: Date = new Date(),
): MonthlyBalanceDatum[] {
  const window = recentMonths(months, now);
  const buckets = new Map(
    window.map((month) => [
      month.key,
      { key: month.key, owe: 0, receive: 0 } satisfies MonthlyBalanceDatum,
    ]),
  );
  const windowStart = window[0]?.start;
  const older = { key: OUTSTANDING_OLDER_KEY, owe: 0, receive: 0 };

  for (const transfer of transfers) {
    if (!isOpenTransfer(transfer.status) || transfer.from_member_id === null) {
      continue;
    }
    const created = transfer.created_at ? new Date(transfer.created_at) : null;
    if (!created || Number.isNaN(created.getTime())) continue;

    // Before the window starts the exact month does not change the answer —
    // it is all "older than the chart" — so fold it into one bucket instead
    // of dropping debt that is still owed.
    const bucket =
      windowStart && created < windowStart
        ? older
        : buckets.get(monthKey(created));
    if (!bucket) continue;

    if (transfer.from_member_id === memberId) bucket.owe += transfer.remaining_amount;
    if (transfer.to_member_id === memberId) bucket.receive += transfer.remaining_amount;
  }

  const rows = [...buckets.values()];
  if (older.owe > 0 || older.receive > 0) rows.unshift(older);
  return rows;
}

function toGroup(
  pair: DebtPair,
  direction: "owe" | "receive",
  transfers: TransferInPair[],
): OpenDebtGroup {
  return {
    counterpartyId: pair.to_member_id,
    counterpartyName: pair.to_member_name || "—",
    direction,
    total: pair.total_amount,
    paid: pair.paid_amount,
    remaining: pair.remaining_amount,
    transfers: transfers.sort(
      (a, b) =>
        new Date(b.created_at).getTime() - new Date(a.created_at).getTime(),
    ),
  };
}

/**
 * Group a member's open debts by counterparty in both directions.
 *
 * `all-pairs` returns `owed` (member pays) and `owed_by` (member is paid);
 * both use the same `to_member_id` convention for the counterparty, so the
 * direction has to be carried alongside.
 */
export function buildOpenDebtGroups(
  owed: DebtPair[],
  owedBy: DebtPair[],
): OpenDebtGroup[] {
  const groups = [
    ...owed
      .filter((pair) => pair.remaining_amount > 0)
      .map((pair) => toGroup(pair, "owe", pair.transfers ?? [])),
    ...owedBy
      .filter((pair) => pair.remaining_amount > 0)
      .map((pair) => toGroup(pair, "receive", pair.transfers ?? [])),
  ];
  return groups.sort((a, b) => b.remaining - a.remaining);
}

export function summarizeOpenDebts(
  groups: OpenDebtGroup[],
  memberId: string,
  transfers: TransferResponse[],
): OpenDebtTotals {
  let owe = 0;
  let receive = 0;
  let openCount = 0;
  let oweCount = 0;
  let receiveCount = 0;
  for (const group of groups) {
    if (group.direction === "owe") {
      owe += group.remaining;
      oweCount += group.transfers.length;
    } else {
      receive += group.remaining;
      receiveCount += group.transfers.length;
    }
    openCount += group.transfers.length;
  }
  const awaitingCount = transfers.filter(
    (t) => t.status === "progressing" && t.to_member_id === memberId,
  ).length;
  return {
    owe,
    receive,
    net: receive - owe,
    openCount,
    oweCount,
    receiveCount,
    awaitingCount,
  };
}

export interface DebtShareSlice {
  key: string;
  label: string;
  direction: "owe" | "receive" | "mixed";
  /** Signed by direction: negative when the member pays. */
  remaining: number;
  /** Absolute amount, the slice size. */
  value: number;
}

export interface DebtShare {
  slices: DebtShareSlice[];
  /** Absolute sum of the chosen side's open amounts. */
  total: number;
  /** Which side the ring describes. */
  direction: "owe" | "receive";
  /** Counterparties folded into the trailing "others" slice. */
  othersCount: number;
}

/**
 * Open debt split by counterparty, largest first, with the tail folded into
 * one "others" slice.
 *
 * The ring describes one side only: what the member still has to pay when
 * there is any payable, otherwise what is owed to them. Mixing both sides
 * would show a total that matches neither KPI and make "share" ambiguous.
 */
export function buildDebtShare(
  groups: OpenDebtGroup[],
  maxSlices: number = 7,
): DebtShare {
  const payables = groups.filter((group) => group.direction === "owe");
  const pool = payables.length > 0 ? payables : groups;
  const direction = payables.length > 0 ? "owe" : "receive";

  const total = pool.reduce((sum, group) => sum + group.remaining, 0);
  const sorted = [...pool].sort((a, b) => b.remaining - a.remaining);
  const head = sorted.slice(0, maxSlices);
  const tail = sorted.slice(maxSlices);

  const slices: DebtShareSlice[] = head.map((group) => ({
    key: `${group.direction}:${group.counterpartyId}`,
    label: group.counterpartyName,
    direction,
    remaining: direction === "owe" ? -group.remaining : group.remaining,
    value: group.remaining,
  }));

  if (tail.length > 0) {
    slices.push({
      key: "others",
      label: "",
      direction,
      remaining:
        direction === "owe"
          ? -tail.reduce((sum, group) => sum + group.remaining, 0)
          : tail.reduce((sum, group) => sum + group.remaining, 0),
      value: tail.reduce((sum, group) => sum + group.remaining, 0),
    });
  }

  return { slices, total, direction, othersCount: tail.length };
}

export interface CompletedSettlement {
  transfer: TransferResponse;
  /** `paid` = the member settled a debt; `received` = someone paid them. */
  direction: "paid" | "received";
  counterpartyName: string;
}

/**
 * Completed settlements in both directions, newest first.
 *
 * A creditor's sheet must show the payments they received, not only the ones
 * they made; filtering by payer alone hid Bob's transfer to Alice from
 * Alice's own history. Top-ups (`from_member_id` null) are credit, not
 * settlements, so they stay out.
 */
export function completedSettlements(
  transfers: TransferResponse[],
  memberId: string,
): CompletedSettlement[] {
  return transfers
    .filter(
      (t) =>
        t.status === "completed" &&
        t.from_member_id !== null &&
        (t.from_member_id === memberId || t.to_member_id === memberId),
    )
    .sort(
      (a, b) =>
        new Date(b.completed_at ?? b.created_at).getTime() -
        new Date(a.completed_at ?? a.created_at).getTime(),
    )
    .map((transfer) => {
      const paid = transfer.from_member_id === memberId;
      return {
        transfer,
        direction: paid ? "paid" : "received",
        counterpartyName: paid
          ? (transfer.to_member_name ?? transfer.to_member_id)
          : (transfer.from_member_name ?? transfer.from_member_id ?? "—"),
      };
    });
}

/**
 * Who may act as the creditor of a group and ask the debtor to pay.
 *
 * A group's creditor is the counterparty when the member owes the money and
 * the member themselves when they are owed it. Staff may act for either
 * side; everyone else only for a debt they are owed. Mirrors the backend's
 * `request_payment` authorisation exactly.
 */
export function canRequestPaymentFor(
  viewer: ViewerIdentity | null | undefined,
  memberId: string,
  group: OpenDebtGroup,
): boolean {
  if (!viewer) return false;
  const creditorId =
    group.direction === "receive" ? memberId : group.counterpartyId;
  return isStaffRole(viewer.role) || viewer.id === creditorId;
}
