import { describe, expect, test } from "bun:test";
import {
  memberNetPosition,
  netPositionFromDebtPairs,
} from "../net-position";
import type { NetDebtPair } from "@/components/members/types/settlement";

describe("member net position", () => {
  test("admin totals and shared pairwise debts agree after a partial payment", () => {
    // Incoming 100k; outgoing 50k with 10k already paid, so 40k remains.
    const admin = memberNetPosition({ credit: 60_000, remaining_debt: 40_000 });
    const shared: NetDebtPair[] = [
      {
        from_member_id: "b",
        to_member_id: "a",
        from_member_name: "B",
        to_member_name: "A",
        net_amount: 100_000,
      },
      {
        from_member_id: "a",
        to_member_id: "b",
        from_member_name: "A",
        to_member_name: "B",
        net_amount: 40_000,
      },
    ];

    expect(admin).toBe(60_000);
    expect(netPositionFromDebtPairs(shared, "a")).toBe(60_000);
  });

  test("a net debtor uses the outstanding side, not credit minus debt", () => {
    expect(memberNetPosition({ credit: 0, remaining_debt: 40_000 })).toBe(
      -40_000,
    );
  });
});
