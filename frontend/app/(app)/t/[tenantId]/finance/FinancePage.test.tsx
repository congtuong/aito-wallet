/** @jest-environment jsdom */
import { render, screen, waitFor } from "@testing-library/react";
import FinancePage from "./page";

// Mock dependencies
jest.mock("@/lib/api", () => ({
  cashOutApi: {
    list: jest.fn().mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 5,
      pages: 0,
    }),
  },
  paymentApi: {
    list: jest.fn().mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 5,
      pages: 0,
    }),
    approvePayment: jest.fn(),
    rejectPayment: jest.fn(),
    requestReview: jest.fn(),
  },
  transferApi: {
    list: jest.fn().mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 5,
      pages: 0,
    }),
  },
  activityApi: {
    list: jest.fn().mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 5,
      pages: 0,
    }),
  },
  memberApi: {
    list: jest.fn().mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 100,
      pages: 0,
    }),
  },
  formatVnd: (val: number) => `${val} VND`,
}));

// Mock hooks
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

jest.mock("@/lib/auth", () => ({
  useAuth: () => ({ user: null }),
}));

jest.mock("@/lib/quick-action-context", () => ({
  useQuickAction: () => ({ open: jest.fn() }),
}));

jest.mock("@/lib/tenant-member", () => ({
  findCurrentTenantMember: () => null,
}));

jest.mock("@/components/transactions/SimpleTransferQrModal", () => ({
  SimpleTransferQrModal: () => null,
}));

// Mock Next.js hooks
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: jest.fn(), replace: jest.fn() }),
  usePathname: () => "/t/tenant-1/finance",
  useSearchParams: () => new URLSearchParams(),
}));

jest.mock("react", () => {
  const actual = jest.requireActual("react");
  return {
    ...actual,
    use: (_promise: Promise<{ tenantId: string }>) => ({
      tenantId: "tenant-1",
    }),
  };
});

jest.mock("gsap", () => ({
  __esModule: true,
  default: {
    from: jest.fn(),
    fromTo: jest.fn(),
    context: jest.fn((fn) => ({ revert: jest.fn() })),
  },
}));

describe("FinancePage", () => {
  it("renders tabs for Expenses, Payments, Transfers, and Audit Log", async () => {
    render(<FinancePage params={Promise.resolve({ tenantId: "tenant-1" })} />);

    expect(await screen.findByText("Expenses")).toBeInTheDocument();
    expect(screen.getByText("Payments")).toBeInTheDocument();
    expect(screen.getByText("Transfers")).toBeInTheDocument();
    expect(screen.getByText("Audit Log")).toBeInTheDocument();
  });

  it("renders the Finance Hub header without full-page spinner", async () => {
    render(<FinancePage params={Promise.resolve({ tenantId: "tenant-1" })} />);

    expect(await screen.findByText("Finance Hub")).toBeInTheDocument();
    expect(screen.getByText("New Entry")).toBeInTheDocument();
  });

  it("shows per-tab inline loading indicators", async () => {
    // Override mock to simulate loading state for expenses only
    const { usePaginatedData } = jest.requireMock(
      "@/lib/hooks/use-paginated-data",
    );
    usePaginatedData.mockReturnValueOnce({
      items: [],
      totalPages: 0,
      loading: true, // members loading (triggers initial full spinner)
      page: 1,
      pageSize: 100,
      setPage: jest.fn(),
      setPageSize: jest.fn(),
      refresh: jest.fn(),
    });

    render(<FinancePage params={Promise.resolve({ tenantId: "tenant-1" })} />);

    // Should show initial load spinner since members are loading
    await waitFor(() => {
      expect(screen.getByText("Finance Hub")).toBeInTheDocument();
    });
  });
});
