import { describe, expect, test } from "bun:test";

import type {
  NetDebtPair,
  SettlementBatchResponse,
} from "@/components/members/types/settlement";
import { summarizePersonalPosition } from "@/components/finance/parts/personal-position";

function pair(
  from: string,
  to: string,
  amount: number,
): NetDebtPair {
  return {
    from_member_id: from,
    to_member_id: to,
    from_member_name: from,
    to_member_name: to,
    net_amount: amount,
  };
}

function batch(
  id: string,
  from: string,
  to: string,
  status: string,
): SettlementBatchResponse {
  return {
    id,
    tenant_id: "t1",
    from_member_id: from,
    to_member_id: to,
    total_amount: 100_000,
    paid_amount: 0,
    remaining_amount: 100_000,
    transfer_count: 1,
    status,
    bank_config_id: null,
    paid_at: null,
    created_by: from,
    transfer_ids: [],
    from_member_name: from,
    to_member_name: to,
  };
}

describe("summarizePersonalPosition", () => {
  test("reads owe/owed directions from member-scoped simplification", () => {
    const pairs = [
      pair("me", "a", 300_000),
      pair("b", "me", 100_000),
      pair("c", "me", 50_000),
    ];

    const result = summarizePersonalPosition("me", pairs, []);

    expect(result.youOwe).toBe(300_000);
    expect(result.youAreOwed).toBe(150_000);
  });

  test("top-up-only credit does not invent a receivable", () => {
    // A positive balance from top-ups has no offsetting debt pair.
    const result = summarizePersonalPosition("me", [], []);

    expect(result.youOwe).toBe(0);
    expect(result.youAreOwed).toBe(0);
  });

  test("zero net position can still have open debts in both directions", () => {
    const pairs = [pair("me", "a", 200_000), pair("b", "me", 200_000)];

    const result = summarizePersonalPosition("me", pairs, []);

    expect(result.youOwe).toBe(200_000);
    expect(result.youAreOwed).toBe(200_000);
  });

  test("counts only open participant batches, outgoing by debtor", () => {
    const batches = [
      batch("1", "me", "a", "pending"),
      batch("2", "me", "b", "progressing"),
      batch("3", "c", "me", "pending"),
      batch("4", "me", "c", "paid"),
      batch("5", "c", "me", "cancelled"),
    ];

    const result = summarizePersonalPosition("me", [], batches);

    expect(result.pendingOutgoing).toBe(2);
    expect(result.activeSettlements).toBe(3);
  });
});
