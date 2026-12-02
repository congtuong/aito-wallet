import { describe, expect, test } from "bun:test";

import type { TransferResponse } from "@/components/transactions/types/transfer";

import { buildPairBreakdown } from "./portal-debt-breakdown";

const ME = "member-me";
const THEM = "member-them";
const pair = { from_member_id: ME, to_member_id: THEM };

function transfer(overrides: Partial<TransferResponse>): TransferResponse {
  return {
    id: "transfer-1",
    tenant_id: "tenant-1",
    from_member_id: ME,
    to_member_id: THEM,
    amount: 50_000,
    paid_amount: 0,
    remaining_amount: 50_000,
    created_by: ME,
    status: "pending",
    settlement_method: "manual",
    created_at: "2026-11-01T00:00:00Z",
    ...overrides,
  };
}

describe("buildPairBreakdown", () => {
  test("keeps an old unpaid invoice behind three newer paid ones", () => {
    const old = transfer({
      id: "old",
      cash_out_id: "old-expense",
      amount: 50_000,
      remaining_amount: 50_000,
      status: "pending",
      created_at: "2026-01-01T00:00:00Z",
    });
    const newerPaid = [1, 2, 3].map((index) =>
      transfer({
        id: `new-${index}`,
        cash_out_id: `new-expense-${index}`,
        amount: 20_000,
        remaining_amount: 0,
        status: "completed",
        created_at: `2026-11-0${index}T00:00:00Z`,
      }),
    );

    const breakdown = buildPairBreakdown(
      pair,
      [old, ...newerPaid],
      {
        "old-expense": "Old court",
        "new-expense-1": "New court 1",
        "new-expense-2": "New court 2",
        "new-expense-3": "New court 3",
      },
      "Charge",
    );

    expect(breakdown.debt).toEqual([
      {
        transferId: "old",
        cashOutId: "old-expense",
        title: "Old court",
        amount: 50_000,
      },
    ]);
    expect(breakdown.offsets).toEqual([]);
  });

  test("separates the reverse transfers that offset the pair", () => {
    const breakdown = buildPairBreakdown(
      pair,
      [
        transfer({ id: "due", remaining_amount: 100_000 }),
        transfer({
          id: "offset",
          from_member_id: THEM,
          to_member_id: ME,
          remaining_amount: 80_000,
          status: "progressing",
        }),
      ],
      {},
      "Charge",
    );

    expect(breakdown.debt.map((item) => item.transferId)).toEqual(["due"]);
    expect(breakdown.offsets.map((item) => item.transferId)).toEqual([
      "offset",
    ]);
    expect(breakdown.offsets[0].title).toBe("Charge");
  });
});
