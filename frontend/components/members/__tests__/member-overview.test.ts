import { describe, expect, test } from "bun:test";

import type { DebtPair } from "@/components/members/types/settlement";
import type { OpenDebtGroup } from "../parts/member-overview";
import type { TransferResponse } from "@/components/transactions/types/transfer";

import {
  canRequestPaymentFor,
  buildDebtShare,
  buildMonthlyFlow,
  buildOutstandingAge,
  buildOpenDebtGroups,
  completedSettlements,
  summarizeOpenDebts,
} from "../parts/member-overview";

const ME = "member-me";
const THEM = "member-them";
// Mid-month timestamps, local time, so month bucketing never straddles a
// timezone boundary.
const NOW = new Date(2026, 5, 20); // 2026-06-20

function transfer(overrides: Partial<TransferResponse>): TransferResponse {
  return {
    id: "transfer-1",
    tenant_id: "tenant-1",
    from_member_id: ME,
    to_member_id: THEM,
    amount: 100_000,
    paid_amount: 0,
    remaining_amount: 100_000,
    created_by: ME,
    status: "pending",
    settlement_method: "manual",
    created_at: "2026-05-15T12:00:00",
    ...overrides,
  };
}

function pair(overrides: Partial<DebtPair>): DebtPair {
  return {
    to_member_id: THEM,
    to_member_name: "Bob",
    total_amount: 100_000,
    paid_amount: 0,
    remaining_amount: 100_000,
    transfer_count: 1,
    transfers: [
      {
        id: "t-1",
        amount: 100_000,
        paid_amount: 0,
        remaining_amount: 100_000,
        description: "Share",
        status: "pending",
        created_at: "2026-05-15T12:00:00",
      },
    ],
    ...overrides,
  };
}

describe("buildOpenDebtGroups", () => {
  test("keeps both directions, drops settled pairs and sorts by remaining", () => {
    const owed = [pair({ remaining_amount: 20_000 })];
    const owedBy = [
      pair({
        to_member_id: "member-alice",
        to_member_name: "Alice",
        remaining_amount: 90_000,
      }),
      pair({ remaining_amount: 0 }),
    ];

    const groups = buildOpenDebtGroups(owed, owedBy);

    expect(groups.map((g) => g.counterpartyName)).toEqual(["Alice", "Bob"]);
    expect(groups.map((g) => g.direction)).toEqual(["receive", "owe"]);
  });

  test("orders each counterparty's transfers newest first", () => {
    const groups = buildOpenDebtGroups(
      [
        pair({
          transfers: [
            {
              id: "old",
              amount: 10_000,
              paid_amount: 0,
              remaining_amount: 10_000,
              description: null,
              status: "pending",
              created_at: "2026-01-01T12:00:00",
            },
            {
              id: "new",
              amount: 20_000,
              paid_amount: 0,
              remaining_amount: 20_000,
              description: null,
              status: "progressing",
              created_at: "2026-05-01T12:00:00",
            },
          ],
        }),
      ],
      [],
    );

    expect(groups[0].transfers.map((t) => t.id)).toEqual(["new", "old"]);
  });
});

describe("buildMonthlyFlow", () => {
  test("buckets incurred debt by creation month and settlements by completion month", () => {
    const flow = buildMonthlyFlow(
      [
        transfer({ amount: 100_000, created_at: "2026-05-15T12:00:00" }),
        transfer({
          id: "paid",
          amount: 60_000,
          status: "completed",
          created_at: "2026-04-15T12:00:00",
          completed_at: "2026-06-02T12:00:00",
        }),
        // Member is only the receiver — not their cash flow.
        transfer({
          id: "incoming",
          amount: 999_999,
          from_member_id: THEM,
          to_member_id: ME,
        }),
        // Raised before the window, settled inside it: the Settled bar must
        // count the month it settled, not disappear with its creation month.
        transfer({
          id: "settled-late",
          amount: 45_000,
          status: "completed",
          created_at: "2025-12-10T12:00:00",
          completed_at: "2026-06-05T12:00:00",
        }),
      ],
      ME,
      3,
      NOW,
    );

    expect(flow.map((d) => d.key)).toEqual(["2026-04", "2026-05", "2026-06"]);
    expect(flow[0]).toMatchObject({ incurred: 60_000, paid: 0 });
    expect(flow[1]).toMatchObject({ incurred: 100_000, paid: 0 });
    // June settles both the April raise and the December one; the December
    // raise itself is outside the window, so only its settlement shows.
    expect(flow[2]).toMatchObject({ incurred: 0, paid: 105_000 });
  });
});

describe("buildOutstandingAge", () => {
  test("does not backfill a debt settled after the month it was raised", () => {
    // Raised in April for 100k, settled in June: not outstanding today, so no
    // April/May bucket may claim it. The chart is an age profile, not a
    // historical balance — paid_amount carries no dated per-transfer events.
    const age = buildOutstandingAge(
      [
        transfer({
          status: "completed",
          amount: 100_000,
          paid_amount: 100_000,
          remaining_amount: 0,
          created_at: "2026-04-10T12:00:00",
          completed_at: "2026-06-05T12:00:00",
        }),
      ],
      ME,
      3,
      NOW,
    );

    expect(age.map((d) => [d.key, d.owe, d.receive])).toEqual([
      ["2026-04", 0, 0],
      ["2026-05", 0, 0],
      ["2026-06", 0, 0],
    ]);
  });

  test("places open debt in the month it was raised, not carried forward", () => {
    const age = buildOutstandingAge(
      [
        transfer({ created_at: "2026-04-10T12:00:00", remaining_amount: 40_000 }),
        transfer({
          id: "incoming",
          from_member_id: THEM,
          to_member_id: ME,
          created_at: "2026-05-10T12:00:00",
          remaining_amount: 25_000,
        }),
      ],
      ME,
      3,
      NOW,
    );

    expect(age.map((d) => [d.key, d.owe, d.receive])).toEqual([
      ["2026-04", 40_000, 0],
      ["2026-05", 0, 25_000],
      ["2026-06", 0, 0],
    ]);
  });

  test("folds open debt older than the window into one bucket", () => {
    const age = buildOutstandingAge(
      [
        transfer({
          created_at: "2025-12-01T12:00:00",
          remaining_amount: 90_000,
        }),
      ],
      ME,
      3,
      NOW,
    );

    expect(age[0]).toEqual({ key: "older", owe: 90_000, receive: 0 });
    expect(age).toHaveLength(4);
  });
});

describe("summarizeOpenDebts", () => {
  test("nets receivables against debt and counts unconfirmed incoming transfers", () => {
    const groups = buildOpenDebtGroups(
      [pair({ remaining_amount: 70_000 })],
      [
        pair({
          to_member_id: "member-alice",
          to_member_name: "Alice",
          remaining_amount: 30_000,
          transfers: [
            {
              id: "in-1",
              amount: 30_000,
              paid_amount: 0,
              remaining_amount: 30_000,
              description: null,
              status: "progressing",
              created_at: "2026-05-01T12:00:00",
            },
          ],
        }),
      ],
    );

    const totals = summarizeOpenDebts(groups, ME, [
      transfer({ id: "in-1", from_member_id: THEM, to_member_id: ME, status: "progressing" }),
      // Outgoing progressing transfers are not "they confirm" work.
      transfer({ id: "out-1", status: "progressing" }),
    ]);

    expect(totals).toEqual({
      owe: 70_000,
      receive: 30_000,
      net: -40_000,
      openCount: 2,
      oweCount: 1,
      receiveCount: 1,
      awaitingCount: 1,
    });
  });
});

describe("buildDebtShare", () => {
  test("splits open debt by counterparty and folds the tail into others", () => {
    const groups = buildOpenDebtGroups(
      [
        pair({ to_member_id: "m-1", to_member_name: "Bob", remaining_amount: 50_000 }),
        pair({ to_member_id: "m-2", to_member_name: "Chi", remaining_amount: 30_000 }),
        pair({ to_member_id: "m-3", to_member_name: "Dung", remaining_amount: 20_000 }),
      ],
      [],
    );

    const share = buildDebtShare(groups, 2);

    expect(share.total).toBe(100_000);
    expect(share.direction).toBe("owe");
    expect(share.othersCount).toBe(1);
    expect(share.slices.map((slice) => slice.label)).toEqual(["Bob", "Chi", ""]);
    // The folded slice keeps its size and signed direction.
    expect(share.slices[2]).toMatchObject({
      value: 20_000,
      remaining: -20_000,
      direction: "owe",
    });
  });

  test("falls back to receivables when nothing is payable", () => {
    const groups = buildOpenDebtGroups(
      [],
      [
        pair({
          to_member_id: "m-2",
          to_member_name: "Chi",
          remaining_amount: 60_000,
        }),
      ],
    );

    const share = buildDebtShare(groups);

    expect(share.direction).toBe("receive");
    expect(share.total).toBe(60_000);
    expect(share.slices).toHaveLength(1);
    expect(share.slices[0]).toMatchObject({
      label: "Chi",
      value: 60_000,
      remaining: 60_000,
    });
  });
});

describe("completedSettlements", () => {
  test("includes payments received, with the payer as counterparty", () => {
    const rows = completedSettlements(
      [
        transfer({
          id: "a",
          status: "completed",
          to_member_name: "Bob",
          completed_at: "2026-05-20T12:00:00",
        }),
        transfer({
          id: "received",
          status: "completed",
          from_member_id: THEM,
          to_member_id: ME,
          from_member_name: "Bob",
          cash_out_id: "co-9",
          cash_out_title: "Sân tháng 5",
          completed_at: "2026-06-05T12:00:00",
        }),
        transfer({ id: "open" }),
        transfer({
          id: "topup",
          status: "completed",
          from_member_id: null,
          to_member_id: ME,
          completed_at: "2026-06-06T12:00:00",
        }),
      ],
      ME,
    );

    expect(rows.map((row) => row.transfer.id)).toEqual(["received", "a"]);
    expect(rows[0]).toMatchObject({
      direction: "received",
      counterpartyName: "Bob",
    });
    expect(rows[1]).toMatchObject({ direction: "paid", counterpartyName: "Bob" });
  });

  test("keeps a received payment after six newer payer-side settlements", () => {
    const newer = Array.from({ length: 6 }, (_, index) =>
      transfer({
        id: `paid-${index}`,
        status: "completed",
        completed_at: `2026-06-0${index + 1}T12:00:00`,
      }),
    );
    const received = transfer({
      id: "bob-paid-alice",
      status: "completed",
      from_member_id: THEM,
      to_member_id: ME,
      from_member_name: "Bob",
      cash_out_id: "co-7",
      cash_out_title: "Sân tháng 4",
      completed_at: "2026-05-01T12:00:00",
    });

    const rows = completedSettlements([...newer, received], ME);

    // The creditor's receipt is still in the list, last by settlement date;
    // the UI's five-row preview hides it behind "Show more" rather than the
    // model dropping it.
    expect(rows.map((row) => row.transfer.id)).toContain("bob-paid-alice");
    expect(rows.at(-1)?.transfer.id).toBe("bob-paid-alice");
    expect(rows.at(-1)?.transfer.cash_out_id).toBe("co-7");
  });

  test("only the creditor side or staff may ask the debtor to pay", () => {
    const owe: OpenDebtGroup = {
      counterpartyId: "creditor-bob",
      counterpartyName: "Bob",
      direction: "owe",
      total: 50_000,
      paid: 20_000,
      remaining: 30_000,
      transfers: [],
    };
    const receive: OpenDebtGroup = {
      counterpartyId: "debtor-cara",
      counterpartyName: "Cara",
      direction: "receive",
      total: 40_000,
      paid: 0,
      remaining: 40_000,
      transfers: [],
    };

    // The creditor of an `owe` group is the counterparty; the debtor and
    // unrelated members cannot act, staff can.
    expect(canRequestPaymentFor({ id: "creditor-bob", role: "member" }, ME, owe)).toBe(true);
    expect(canRequestPaymentFor({ id: ME, role: "member" }, ME, owe)).toBe(false);
    expect(canRequestPaymentFor({ id: "someone-else", role: "member" }, ME, owe)).toBe(false);
    expect(canRequestPaymentFor({ id: "admin-x", role: "admin" }, ME, owe)).toBe(true);

    // A `receive` group flips the sides: the displayed member is the creditor.
    expect(canRequestPaymentFor({ id: ME, role: "member" }, ME, receive)).toBe(true);
    expect(canRequestPaymentFor({ id: "debtor-cara", role: "member" }, ME, receive)).toBe(false);
    expect(canRequestPaymentFor(null, ME, receive)).toBe(false);
  });
});
