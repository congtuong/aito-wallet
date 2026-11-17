import { describe, expect, it } from "bun:test";
import { buildCategoryData, buildColumnData } from "../dashboard-chart-data";
import type { CashOutResponse } from "@/components/cash-out/types/cash-out";
import type { TransferResponse } from "@/components/transactions/types/transfer";

function cashOut(overrides: Partial<CashOutResponse>): CashOutResponse {
  const now = new Date().toISOString();
  return {
    id: crypto.randomUUID(),
    tenant_id: "t",
    created_by: "m",
    paid_by: "m",
    title: "Expense",
    category: "booking",
    total_amount: 100000,
    discount_amount: 0,
    status: "closed",
    line_items: [],
    approvals: [],
    approvals_required: 1,
    approvals_count: 1,
    rejections_count: 0,
    created_at: now,
    ...overrides,
  };
}

describe("dashboard chart data", () => {
  it("excludes pending approvals from category spend", () => {
    const data = buildCategoryData(
      [
        cashOut({ status: "closed", total_amount: 100000 }),
        cashOut({ status: "pending_approval", total_amount: 500000 }),
      ],
      (category) => category,
    );
    expect(data).toEqual([{ name: "booking", value: 100000 }]);
  });

  it("counts partial transfer payments as settled", () => {
    const now = new Date().toISOString();
    const transfer = (
      overrides: Partial<TransferResponse>,
    ): TransferResponse => ({
      id: crypto.randomUUID(),
      tenant_id: "t",
      from_member_id: "a",
      to_member_id: "b",
      amount: 50_000,
      paid_amount: 0,
      remaining_amount: 50_000,
      created_by: "a",
      status: "pending",
      settlement_method: "manual",
      created_at: now,
      ...overrides,
    });

    const days = buildColumnData(
      [],
      [
        transfer({ amount: 100_000, paid_amount: 100_000, remaining_amount: 0, status: "completed" }),
        transfer({ amount: 50_000, paid_amount: 20_000, remaining_amount: 30_000, status: "partially_paid" }),
      ],
      "en",
    );

    expect(days.reduce((sum, day) => sum + day.settled, 0)).toBe(120_000);
    expect(days.reduce((sum, day) => sum + day.net, 0)).toBe(-120_000);
  });

  it("excludes pending approvals from daily owed totals", () => {
    const days = buildColumnData(
      [
        cashOut({ status: "closed", total_amount: 100000 }),
        cashOut({ status: "pending_approval", total_amount: 500000 }),
      ],
      [],
      "en",
    );
    expect(days.reduce((sum, day) => sum + day.owed, 0)).toBe(100000);
  });
});
