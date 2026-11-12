import { describe, expect, jest, test } from "bun:test";
import { render, screen } from "@testing-library/react";

import {
  PaymentsView,
  TransfersView,
  type FinanceTabState,
} from "@/components/finance/FinanceTabViews";

function emptySlice(totalPages: number, page = 2) {
  return {
    items: [],
    loading: false,
    page,
    pageSize: 5,
    totalPages,
    setPage: jest.fn(),
    setPageSize: jest.fn(),
  };
}

function makeState(overrides: Partial<FinanceTabState>): FinanceTabState {
  return {
    tenantId: "tenant-1",
    intlLocale: "en-US",
    currentMember: null,
    isProcessing: null,
    members: [],
    expenses: emptySlice(0),
    payments: emptySlice(0),
    transfers: emptySlice(0),
    activities: emptySlice(0),
    t: (key) => key,
    handlers: {
      onOpenCashOut: jest.fn(),
      onOpenQr: jest.fn(),
      onApprove: jest.fn(),
      onReject: jest.fn(),
      onRequestReview: jest.fn(),
      onDelete: jest.fn(),
    },
    helpers: {
      getTransferStatusColor: () => "",
      getActionBadgeVariant: () => "outline",
      canApprove: () => false,
    },
    ...overrides,
  };
}

describe("filtered finance slices", () => {
  test("payments keep the pager when a page holds only hidden rows", () => {
    // Cancelled/rejected rows are filtered after server pagination; page 2
    // can be empty while pages 1 and 3 still hold visible payments.
    render(<PaymentsView s={makeState({ payments: emptySlice(3) })} />);

    expect(
      screen.getByText("finance.activity.emptyFiltered.title"),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Previous page")).toBeInTheDocument();
  });

  test("transfers keep the pager when a page holds only hidden rows", () => {
    render(<TransfersView s={makeState({ transfers: emptySlice(3) })} />);

    expect(screen.getByLabelText("Next page")).toBeInTheDocument();
  });

  test("a truly empty list still shows the plain empty state", () => {
    render(<PaymentsView s={makeState({ payments: emptySlice(0) })} />);

    expect(screen.getByText("finance.payments.empty.title")).toBeInTheDocument();
    expect(screen.queryByLabelText("Previous page")).toBeNull();
  });
});
