/** @jest-environment jsdom */
import { render, screen, waitFor } from "@testing-library/react";
import ReportsPage from "../page";

// Mock API — track call counts
const mockSummary = jest.fn().mockResolvedValue({
  total_payments: 100000,
  total_cash_outs: 50000,
  total_transfers: 30000,
  by_category: [],
});

const mockMonthly = jest.fn().mockResolvedValue([]);
const mockDebts = jest.fn().mockResolvedValue({
  items: [],
  total: 0,
  page: 1,
  page_size: 5,
  pages: 0,
});
const mockExportCsv = jest.fn().mockResolvedValue({
  data: "csv",
  content_type: "text/csv",
});

jest.mock("@/lib/api", () => ({
  reportApi: {
    summary: mockSummary,
    monthly: mockMonthly,
    debts: mockDebts,
    exportCsv: mockExportCsv,
  },
  formatVnd: (val: number) => `${val} VND`,
}));

jest.mock("@/lib/hooks/use-paginated-data", () => ({
  usePaginatedData: jest.fn().mockReturnValue({
    items: [],
    totalPages: 0,
    loading: false,
    page: 1,
    pageSize: 5,
    setPage: jest.fn(),
    setPageSize: jest.fn(),
    refresh: jest.fn(),
  }),
}));

jest.mock("@/lib/hooks/use-initial-animation", () => ({
  useInitialAnimation: jest.fn(),
}));

jest.mock("@/lib/hooks/use-list-animation", () => ({
  useListAnimation: jest.fn(),
}));

jest.mock("@/components/DebtGraph", () => ({
  DebtGraph: () => <div data-testid="debt-graph">Debt Graph</div>,
}));

jest.mock("next/navigation", () => ({
  useParams: () => ({ tenantId: "tenant-1" }),
}));

jest.mock("gsap", () => ({
  __esModule: true,
  default: {
    from: jest.fn(),
    context: jest.fn((fn) => ({ revert: jest.fn() })),
  },
}));

describe("ReportsPage", () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it("fetches summary and monthly once on mount", async () => {
    render(<ReportsPage />);

    await waitFor(() => {
      expect(screen.getByText("Reports")).toBeInTheDocument();
    });

    // Static data fetched once
    expect(mockSummary).toHaveBeenCalledTimes(1);
    expect(mockMonthly).toHaveBeenCalledTimes(1);
  });

  it("renders all three tabs", async () => {
    render(<ReportsPage />);

    expect(await screen.findByText("Summary")).toBeInTheDocument();
    expect(screen.getByText("Monthly")).toBeInTheDocument();
    expect(screen.getByText("Debts")).toBeInTheDocument();
  });

  it("renders the Export CSV button", async () => {
    render(<ReportsPage />);

    expect(await screen.findByText("Export CSV")).toBeInTheDocument();
  });

  it("shows static loading state before data loads", () => {
    // Override mock to not resolve immediately
    mockSummary.mockReturnValue(new Promise(() => {}));
    mockMonthly.mockReturnValue(new Promise(() => {}));

    render(<ReportsPage />);

    expect(screen.getByText("Loading reports...")).toBeInTheDocument();
  });
});
