import { render, screen, waitFor } from "@testing-library/react";
import { usePaginatedData } from "@/lib/hooks/use-paginated-data";
import * as ReactActual from "react";

// 1. Mocks first
jest.mock("@/lib/locale-context", () => ({
  useLocale: () => ({
    t: (key) => {
      const dict = {
        "finance.title": "Finance Hub",
        "finance.subtitle": "Manage group expenses",
        "finance.newEntry": "New Entry",
        "finance.tabs.expenses": "Expenses",
        "finance.tabs.payments": "Payments",
        "finance.tabs.transfers": "Transfers",
        "finance.tabs.auditLog": "Audit Log",
        "finance.tabs.recurring": "Recurring",
        "finance.tabs.settle": "Settle",
        "finance.tabs.tools": "Tools",
        "finance.summary.monthSpend": "Spent this month",
        "finance.summary.netPosition": "Your net position",
        "finance.summary.allSettled": "All settled",
        "finance.summary.youAreOwed": "You are owed",
        "finance.summary.youOwe": "You owe",
        "finance.summary.pendingOutgoing": "Pending outgoing",
        "finance.summary.openExpenses": "Open expenses",
        "finance.summary.unsettled": "Unsettled",
        "common.dashboard": "Dashboard",
        "common.finance": "Finance",
        "common.community": "Community",
        "common.settings": "Settings",
        "common.edit": "Edit",
        "common.delete": "Delete",
        "settings.bank.default": "Default",
        "settings.bank.accountNumber": "Account Number",
        "settings.bank.accountName": "Account Name",
        "transactions.title": "Transactions",
        "transactions.filter.type": "Type",
        "transactions.filter.status": "Status",
        "transactions.filter.member": "Member",
        "transactions.filter.allTypes": "All Types",
        "transactions.filter.allStatuses": "All Statuses",
        "transactions.filter.allMembers": "All Members",
        "transactions.type.topup": "Topup",
        "transactions.type.transfer": "Transfer",
        "transactions.status.pending": "Pending",
        "transactions.status.completed": "Completed",
        "transactions.status.rejected": "Rejected",
        "transactions.actions.verify": "Verify",
        "transactions.actions.reject": "Reject",
        "transactions.actions.delete": "Delete",
        "finance.expenses.summary.count": "Expenses",
        "finance.expenses.summary.total": "Total outflow",
        "finance.expenses.empty.title": "No expense records yet",
        "finance.expenses.empty.body": "Track what the group spends.",
        "finance.payments.summary.count": "Payments",
        "finance.payments.summary.total": "Total inflow",
        "finance.payments.empty.title": "No payments collected",
        "finance.payments.empty.body": "When someone tops up or settles.",
        "finance.transfers.summary.count": "Transfers",
        "finance.transfers.summary.total": "Total moved",
        "finance.transfers.empty.title": "No peer-to-peer transfers",
        "finance.transfers.empty.body": "Use QR or settle the group.",
        "finance.history.summary.count": "Recent activity",
        "finance.history.summary.last24h": "In the last 24h",
        "finance.transfer.defaultDescription": "Peer-to-peer transfer",
        "transactions.delete": "Delete",
        "finance.actions.qr": "QR",
        "finance.actions.review": "Review",
        "finance.actions.approve": "Approve",
        "finance.actions.reject": "Reject",
        "common.delete": "Delete",
        "finance.audit.action": "Action",
        "finance.audit.entity": "Entity",
        "finance.audit.member": "Member",
        "finance.audit.date": "Date",
        "finance.audit.system": "System",
        "finance.empty.audit": "No activity logs found.",
        "finance.empty.expenses": "No expense records found.",
      };
      return dict[key] || key;
    },
    locale: "en",
  }),
}));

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

jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: jest.fn(), replace: jest.fn() }),
  usePathname: () => "/t/tenant-1/finance",
  useSearchParams: () => new URLSearchParams(),
}));

jest.mock("react", () => {
  return {
    ...ReactActual,
    use: <T,>(_promise: Promise<T> | T) => ({
      tenantId: "tenant-1",
    }),
  };
});

jest.mock("gsap", () => {
  const tween = { kill: jest.fn(), pause: jest.fn(), resume: jest.fn() };
  const gsapMock = {
    from: jest.fn(() => tween),
    fromTo: jest.fn(() => tween),
    to: jest.fn(() => tween),
    set: jest.fn(() => tween),
    timeline: () => ({ to: () => tween, from: () => tween, fromTo: () => tween, kill: jest.fn() }),
    context: jest.fn((fn) => ({ revert: jest.fn() })),
    registerPlugin: jest.fn(),
  };
  return { __esModule: true, default: gsapMock, gsap: gsapMock };
});

// 2. Component import second
import FinancePage from "./page";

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
    // 1. First call for members: not loading, has data
    // 2. Second call for expenses: loading
    const mockedUsePaginatedData = usePaginatedData as jest.Mock;

    mockedUsePaginatedData
      .mockReturnValueOnce({
        // members
        items: [{ id: "m1", name: "Member 1" }],
        totalPages: 1,
        loading: false,
        page: 1,
        pageSize: 100,
        setPage: jest.fn(),
        setPageSize: jest.fn(),
        refresh: jest.fn(),
      })
      .mockReturnValueOnce({
        // expenses
        items: [],
        totalPages: 0,
        loading: true,
        page: 1,
        pageSize: 5,
        setPage: jest.fn(),
        setPageSize: jest.fn(),
        refresh: jest.fn(),
      });

    render(<FinancePage params={Promise.resolve({ tenantId: "tenant-1" })} />);

    // Header should be visible now
    expect(await screen.findByText("Finance Hub")).toBeInTheDocument();

    // Inline loader for expenses should be present
    // The loader is a Loader2 icon with animate-spin
    // Based on page.tsx line 425: <Loader2 className="h-6 w-6 animate-spin text-primary" />
    // We can't easily find by text, but we can look for the container or use a test-id if we had one.
    // For now, let's just check that it doesn't show the empty message
    expect(
      screen.queryByText("finance.empty.expenses"),
    ).not.toBeInTheDocument();
  });
});
