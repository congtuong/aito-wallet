/**
 * The header totals count confirmed money only.
 *
 * The rows stay in the list so they can be acted on, but an unconfirmed
 * expense/payment/transfer must not inflate "Tổng chi / thu / chuyển".
 */
import { describe, expect, jest, test } from "bun:test";
import { render, screen } from "@testing-library/react";

import {
  ExpensesView,
  PaymentsView,
  TransfersView,
  type FinanceTabState,
} from "@/components/finance/FinanceTabViews";
import { formatVnd } from "@/lib/api";

function slice<T>(items: T[]): FinanceTabState["expenses"] {
  return {
    items,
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
    expenses: slice([]),
    payments: slice([]),
    transfers: slice([]),
    activities: slice([]),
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

const totalText = () => screen.getByTestId("tab-summary-total").textContent;

describe("finance header totals", () => {
  test("expenses: pending approvals are not spend", () => {
    const state = makeState({
      expenses: slice([
        { id: "a", status: "closed", total_amount: 100_000 },
        { id: "b", status: "pending_approval", total_amount: 50_000 },
      ] as never),
    });
    render(<ExpensesView s={state} />);

    expect(totalText()).toContain(formatVnd(100_000));
    expect(totalText()).not.toContain(formatVnd(150_000));
  });

  test("payments: an unverified claim is not income", () => {
    const state = makeState({
      payments: slice([
        { id: "a", status: "completed", amount: 80_000 },
        { id: "b", status: "pending", amount: 20_000 },
      ] as never),
    });
    render(<PaymentsView s={state} />);

    expect(totalText()).toContain(formatVnd(80_000));
    expect(totalText()).not.toContain(formatVnd(100_000));
  });

  test("transfers: partial payments count only money moved", () => {
    const state = makeState({
      transfers: slice([
        { id: "a", status: "completed", amount: 60_000, paid_amount: 60_000 },
        { id: "b", status: "partially_paid", amount: 40_000, paid_amount: 10_000 },
        { id: "c", status: "pending", amount: 30_000, paid_amount: 0 },
      ] as never),
    });
    render(<TransfersView s={state} />);

    expect(totalText()).toContain(formatVnd(70_000));
    expect(totalText()).not.toContain(formatVnd(130_000));
  });
});
