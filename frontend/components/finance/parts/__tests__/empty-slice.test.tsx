import { describe, expect, jest, test } from "bun:test";
import { render, screen } from "@testing-library/react";

import {
  PaymentsView,
  TransfersView,
  type FinanceTabState,
} from "@/components/finance/FinanceTabViews";

function emptySlice(totalPages: number, page = 1) {
  return {
    items: [],
    total: 0,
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
    isProcessing: () => false,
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
  } as unknown as FinanceTabState;
}

describe("empty finance slices", () => {
  test("payments show the plain empty state without a pager", () => {
    render(<PaymentsView s={makeState({ payments: emptySlice(0) })} />);

    expect(
      screen.getByText("finance.payments.empty.title"),
    ).toBeInTheDocument();
    expect(screen.queryByLabelText("Previous page")).toBeNull();
  });

  test("transfers show the plain empty state without a pager", () => {
    render(<TransfersView s={makeState({ transfers: emptySlice(0) })} />);

    expect(
      screen.getByText("finance.transfers.empty.title"),
    ).toBeInTheDocument();
    expect(screen.queryByLabelText("Next page")).toBeNull();
  });
});
