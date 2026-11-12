/**
 * The detail header must credit the member who filed the expense.
 *
 * The sheet used to show only the category and the creation date, so the payer
 * and the creator were indistinguishable whenever someone fronted a bill that
 * another member entered.
 */
import { describe, test, expect, jest } from "bun:test";

import { render, screen } from "@testing-library/react";

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    locale: "en",
    t: (key: string, vars?: Record<string, string | number>) => {
      const dict: Record<string, string> = {
        "cashOut.detail.createdBy": "Created by {{name}}",
        "cashOut.detail.createdOn": "Created on",
        "cashOut.category.booking": "Booking",
        "finance.status.cashout.closed": "Closed",
      };
      const template = dict[key] ?? key;
      return template.replace(/\{\{(\w+)\}\}/g, (_, name) =>
        String(vars?.[name] ?? ""),
      );
    },
  }),
}));

import { Sheet, SheetContent } from "@/components/cash-out/ui/sheet";
import { CashOutDetailHeader } from "../CashOutDetailHeader";
import type { CashOutResponse } from "@/components/cash-out/types/cash-out";

const cashOut: CashOutResponse = {
  id: "cashout-1",
  tenant_id: "tenant-1",
  created_by: "member-an",
  paid_by: "member-treasurer",
  title: "Saturday court",
  category: "booking",
  total_amount: 200_000,
  discount_amount: 0,
  status: "closed",
  line_items: [],
  approvals: [],
  approvals_required: 2,
  approvals_count: 2,
  rejections_count: 0,
  created_at: "2026-11-10T09:00:00Z",
  closed_at: "2026-11-10T10:00:00Z",
};

describe("CashOutDetailHeader", () => {
  test("shows who created the expense", () => {
    render(
      <Sheet open>
        <SheetContent>
          <CashOutDetailHeader
            cashOut={cashOut}
            createdByName="An"
            t={(key, vars) => {
              const dict: Record<string, string> = {
                "cashOut.detail.createdBy": "Created by {{name}}",
                "cashOut.detail.createdOn": "Created on",
                "cashOut.category.booking": "Booking",
              };
              return (dict[key] ?? key).replace(/\{\{(\w+)\}\}/g, (_, name) =>
                String(vars?.[name] ?? ""),
              );
            }}
          />
        </SheetContent>
      </Sheet>,
    );

    expect(screen.getByText(/Created by An/)).toBeInTheDocument();
    expect(screen.getByText("Saturday court")).toBeInTheDocument();
  });
});
