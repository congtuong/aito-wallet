import { render, screen, waitFor } from "@testing-library/react";
import * as ReactActual from "react";

const mockTransferApi = {
  list: jest.fn().mockResolvedValue({
    items: [],
    total: 0,
    page: 1,
    page_size: 5,
    pages: 0,
  }),
  debtSummary: jest.fn().mockResolvedValue({
    total_pending_amount: 300000,
    pending_count: 4,
    progressing_count: 2,
    my_pending_amount: 120000,
  }),
};

const mockSettlementApi = {
  debtPairs: jest.fn().mockResolvedValue([]),
  list: jest.fn().mockResolvedValue([]),
};

const mockMemberApi = {
  list: jest.fn().mockResolvedValue({
    items: [
      {
        id: "member-1",
        name: "Debtor",
        role: "member",
        user_id: "user-1",
        balance: -120000,
      },
    ],
    total: 1,
    page: 1,
    page_size: 100,
    pages: 1,
  }),
};

const mockUsePaginatedData = jest.fn().mockReturnValue({
  items: [],
  totalPages: 0,
  loading: false,
  page: 1,
  pageSize: 5,
  setPage: jest.fn(),
  setPageSize: jest.fn(),
  refresh: jest.fn(),
});

jest.mock("@/lib/api", () => ({
  memberApi: mockMemberApi,
  transferApi: mockTransferApi,
  paymentApi: {
    approvePayment: jest.fn(),
  },
  settlementApi: mockSettlementApi,
  formatVnd: (value: number) => `${value} VND`,
}));

jest.mock("@/lib/auth", () => ({
  useAuth: () => ({ user: { id: "user-1" } }),
}));

jest.mock("@/lib/tenant-member", () => ({
  findCurrentTenantMember: (members: Array<{ user_id?: string; id: string }>, userId?: string) =>
    members.find((member) => member.user_id === userId) ?? null,
}));

jest.mock("@/lib/hooks/use-paginated-data", () => ({
  usePaginatedData: (...args: unknown[]) => mockUsePaginatedData(...args),
}));

jest.mock("@/lib/locale-context", () => ({
  useLocale: () => ({
    t: (key: string, params?: Record<string, string | number>) => {
      const dict: Record<string, string> = {
        "debts.title": "Debt Registry",
        "debts.subtitle": "Track debts",
        "debts.searchPlaceholder": "Search debts",
        "debts.tabs.all": "All",
        "debts.tabs.pending": "Pending",
        "debts.tabs.progressing": "Progressing",
        "debts.tabs.completed": "Completed",
        "debts.summary.pendingDebt": "Pending Debt",
        "debts.summary.pendingTransfers": `Across ${params?.count ?? 0} pending transfers`,
        "debts.summary.outstanding": "Your Outstanding Debt",
        "debts.summary.haveDebt": "You have pending settlements to make.",
        "debts.summary.clear": "You're all clear!",
        "debts.summary.awaitingVerification": "Awaiting Verification",
        "debts.summary.reviewing": "Transfers currently being reviewed by recipients.",
        "debts.settleAll.title": "Settle All",
        "debts.settleAll.subtitle": "Pay off all debts to one person in a single transfer.",
        "settlement.tab.title": "Settlements",
        "settlement.tab.empty": "No settlement batches.",
        "debts.empty.none": "No debts",
      };
      return dict[key] ?? key;
    },
  }),
}));

jest.mock("@/components/transactions/SimpleTransferQrModal", () => ({
  SimpleTransferQrModal: () => null,
}));

jest.mock("@/components/transactions/SettlementQrModal", () => ({
  SettlementQrModal: () => null,
}));

jest.mock("@/components/ui/pagination-controls", () => ({
  PaginationControls: () => null,
}));

jest.mock("sonner", () => ({
  toast: {
    success: jest.fn(),
    error: jest.fn(),
  },
}));

jest.mock("gsap", () => ({
  __esModule: true,
  default: {
    from: jest.fn(),
    fromTo: jest.fn(),
    context: jest.fn(() => ({ revert: jest.fn() })),
  },
}));

jest.mock("react", () => ({
  ...ReactActual,
  use: <T,>(_promise: Promise<T> | T) => ({ tenantId: "tenant-1" }),
}));

import DebtsPage from "./page";

describe("DebtsPage", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockTransferApi.debtSummary.mockResolvedValue({
      total_pending_amount: 300000,
      pending_count: 4,
      progressing_count: 2,
      my_pending_amount: 120000,
    });
    mockSettlementApi.debtPairs.mockResolvedValue([]);
    mockSettlementApi.list.mockResolvedValue([]);
  });

  it("renders personal summary values instead of tenant-global summary totals", async () => {
    render(<DebtsPage params={Promise.resolve({ tenantId: "tenant-1" })} />);

    expect(await screen.findByText("Debt Registry")).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getAllByText("120000 VND").length).toBeGreaterThanOrEqual(2);
    });
    expect(screen.queryByText("300000 VND")).not.toBeInTheDocument();
    expect(screen.queryByText("2")).not.toBeInTheDocument();
  });

  it("requests settlement batches with participant scope", async () => {
    render(<DebtsPage params={Promise.resolve({ tenantId: "tenant-1" })} />);

    expect(await screen.findByText("Debt Registry")).toBeInTheDocument();

    const settlementsTab = screen.getByRole("button", { name: "Settlements" });
    settlementsTab.click();

    await waitFor(() => {
      expect(mockSettlementApi.list).toHaveBeenCalledWith("tenant-1", undefined, "participant");
    });
  });
});
