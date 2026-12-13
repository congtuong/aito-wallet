import { describe, expect, test } from "bun:test";
import { buildMonthlyFlowData } from "@/components/finance/parts/finance-overview-data";

describe("buildMonthlyFlowData", () => {
  test("zero-fills quiet months instead of skipping them", () => {
    const data = buildMonthlyFlowData(
      [
        { month: "2026-09-01", total_payments: 100, total_cash_outs: 40, total_transfers: 0 },
        { month: "2026-12-01", total_payments: 300, total_cash_outs: 90, total_transfers: 0 },
      ],
      "en-US",
      4,
      new Date(2026, 11, 15),
    );

    expect(data.map((d) => d.key)).toEqual([
      "2026-09",
      "2026-10",
      "2026-11",
      "2026-12",
    ]);
    expect(data.map((d) => d.collected)).toEqual([100, 0, 0, 300]);
    expect(data.map((d) => d.spend)).toEqual([40, 0, 0, 90]);
  });

  test("maps only the requested window and ignores rows outside it", () => {
    const data = buildMonthlyFlowData(
      [
        { month: "2025-01-01", total_payments: 999, total_cash_outs: 999, total_transfers: 0 },
        { month: "2026-06-01", total_payments: 10, total_cash_outs: 20, total_transfers: 0 },
      ],
      "en-US",
      2,
      new Date(2026, 5, 10),
    );

    expect(data).toHaveLength(2);
    expect(data[1]).toMatchObject({ key: "2026-06", collected: 10, spend: 20 });
    expect(data[0]).toMatchObject({ key: "2026-05", collected: 0, spend: 0 });
  });
});
