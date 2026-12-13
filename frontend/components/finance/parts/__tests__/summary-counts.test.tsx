/**
 * Slice headers describe the whole list, not the page on screen.
 *
 * The header used to sum `items`, so the count and total changed as the user
 * paged and undercounted the ledger. The fix reads the server's `total`.
 */
import { describe, expect, jest, test } from "bun:test";
import { render, screen } from "@testing-library/react";

import {
  ExpensesView,
  PaymentsView,
  TransfersView,
  type FinanceTabState,
} from "@/components/finance/FinanceTabViews";

function slice<T>(items: T[], total: number): FinanceTabState["expenses"] {
  return {
    items,
    total,
    loading: false,
    page: 1,
    pageSize: 10,
    totalPages: 1,
    setPage: jest.fn(),
    setPageSize: jest.fn(),
  } as FinanceTabState["expenses"];
}

function makeState(overrides: Partial<FinanceTabState>): FinanceTabState {
  const noop = jest.fn();
  return {
    tenantId: "tenant-1",
    intlLocale: "en-US",
    currentMember: null,
    isProcessing: () => false,
    members: [],
    expenses: slice([], 0),
    payments: slice([], 0),
    transfers: slice([], 0),
    activities: slice([], 0),
    t: (key) => key,
    handlers: {
      onOpenCashOut: noop,
      onOpenQr: noop,
      onApprove: noop,
      onReject: noop,
      onRequestReview: noop,
      onDelete: noop,
    },
    helpers: {
      getTransferStatusColor: () => "text-foreground",
      getActionBadgeVariant: () => "outline",
      canApprove: () => false,
    },
    ...overrides,
  } as unknown as FinanceTabState;
}

describe("finance header counts", () => {
  test("expenses: header count is the server total, not the page length", () => {
    const state = makeState({
      expenses: slice(
        [
          { id: "a", status: "closed", total_amount: 100_000 },
          { id: "b", status: "pending_approval", total_amount: 50_000 },
        ] as never,
        37,
      ),
    });
    render(<ExpensesView s={state} />);

    expect(screen.getByTestId("tab-summary-count").textContent).toBe("37");
  });

  test("payments: header count is the server total, not the page length", () => {
    const state = makeState({
      payments: slice(
        [{ id: "a", status: "completed", amount: 80_000 }] as never,
        128,
      ),
    });
    render(<PaymentsView s={state} />);

    expect(screen.getByTestId("tab-summary-count").textContent).toBe("128");
  });

  test("transfers: header count is the server total, not the page length", () => {
    const state = makeState({
      transfers: slice(
        [
          {
            id: "a",
            status: "completed",
            amount: 60_000,
            paid_amount: 60_000,
          },
        ] as never,
        512,
      ),
    });
    render(<TransfersView s={state} />);

    expect(screen.getByTestId("tab-summary-count").textContent).toBe("512");
  });
});
