import { describe, expect, test } from "bun:test";
import { memberNetPosition, netPositionFromDebtPairs } from "../net-position";
import type { NetDebtPair } from "@/components/members/types/settlement";

const pair = (
  from: string,
  to: string,
  amount: number,
): NetDebtPair => ({
  from_member_id: from,
  to_member_id: to,
  from_member_name: from,
  to_member_name: to,
  net_amount: amount,
});

describe("member net position", () => {
  test.each([
    {
      label: "net debtor",
      balance: -10_000,
      credit: 0,
      remainingDebt: 40_000,
      incoming: 30_000,
      outgoing: 40_000,
      expected: -10_000,
    },
    {
      label: "settled",
      balance: 0,
      credit: 0,
      remainingDebt: 40_000,
      incoming: 40_000,
      outgoing: 40_000,
      expected: 0,
    },
    {
      label: "net creditor",
      balance: 60_000,
      credit: 60_000,
      remainingDebt: 40_000,
      incoming: 100_000,
      outgoing: 40_000,
      expected: 60_000,
    },
  ])(
    "$label uses the signed balance, not clamped credit",
    ({ balance, credit, remainingDebt, incoming, outgoing, expected }) => {
      expect(
        memberNetPosition({ balance, credit, remaining_debt: remainingDebt }),
      ).toBe(expected);

      const pairs = [
        pair("b", "a", incoming),
        pair("a", "b", outgoing),
      ];
      expect(netPositionFromDebtPairs(pairs, "a")).toBe(expected);
    },
  );
});
