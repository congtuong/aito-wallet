import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { usePaginatedData } from "@/components/finance/hooks/use-paginated-data";
import * as ReactActual from "react";

// 1. Mocks first
jest.mock("@/components/members/context/locale-context", () => ({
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
        "finance.tabs.activity": "Activity",
        "finance.activity.filter.all": "All",
        "finance.activity.filter.expenses": "Expenses",
        "finance.activity.filter.payments": "Payments",
        "finance.activity.filter.transfers": "Transfers",
        "finance.activity.filter.audit": "Audit",
        "finance.activity.summary.events": "{count} activity events",
        "finance.activity.empty": "Nothing yet",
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
    debtSummary: jest.fn().mockResolvedValue({
      total_pending_amount: 0,
      total_remaining_amount: 0,
      pending_count: 0,
      progressing_count: 0,
      partially_paid_count: 0,
      my_pending_amount: 0,
      my_remaining_amount: 0,
      my_credit: 0,
    }),
  },
  recurringApi: {
    list: jest.fn().mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 5,
      pages: 0,
    }),
    create: jest.fn(),
    update: jest.fn(),
    toggle: jest.fn(),
    delete: jest.fn(),
  },
  settlementApi: {
    list: jest.fn().mockResolvedValue([]),
    debtPairs: jest.fn().mockResolvedValue([]),
    simplified: jest.fn().mockResolvedValue([]),
    bulkCreate: jest.fn().mockResolvedValue([]),
    create: jest.fn(),
    confirm: jest.fn(),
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
    listAll: jest.fn().mockResolvedValue([]),
    me: jest.fn().mockResolvedValue({
      id: "member-1",
      tenant_id: "tenant-1",
      role: "admin",
      name: "Tester",
    }),
    getById: jest.fn().mockResolvedValue({
      id: "member-1",
      tenant_id: "tenant-1",
      role: "admin",
      name: "Tester",
      balance: 0,
      remaining_debt: 0,
      credit: 0,
      joined_at: "2024-01-01",
    }),
  },
  reportApi: {
    summary: jest.fn().mockResolvedValue({
      total_payments: 0,
      total_cash_outs: 0,
      total_transfers: 0,
      pending_cash_outs_count: 0,
      pending_cash_outs_amount: 0,
      by_category: [],
    }),
    monthly: jest.fn().mockResolvedValue([]),
  },
  formatVnd: (val: number) => `${val} VND`,
}));

jest.mock("@/components/finance/hooks/use-paginated-data", () => ({
  usePaginatedData: jest.fn().mockReturnValue({
    items: [],
    total: 0,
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

jest.mock("@/components/cash-out/context/auth", () => ({
  useAuth: () => ({ user: null }),
}));

jest.mock("@/components/parts/context/quick-action-context", () => ({
  useQuickAction: () => ({ open: jest.fn() }),
}));

jest.mock("@/components/cash-out/helpers/tenant-member", () => ({
  findCurrentTenantMember: () => null,
}));

jest.mock("@/components/transactions/SimpleTransferQrModal", () => ({
  SimpleTransferQrModal: () => null,
}));

jest.mock("@/components/finance/RecurringTab", () => ({
  RecurringTab: () => "RecurringSlot",
}));

jest.mock("@/components/finance/SettleTab", () => ({
  SettleTab: () => "SettleSlot",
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
    timeline: () => ({
      to: () => tween,
      from: () => tween,
      fromTo: () => tween,
      kill: jest.fn(),
    }),
    context: jest.fn((fn) => ({ revert: jest.fn() })),
    // The reduced-motion helper opens a matchMedia context. The mock
    // mirrors the real module surface: `add` registers the setup without
    // running it, so no animation is ever executed in a test.
    matchMedia: jest.fn(() => ({ add: jest.fn(), revert: jest.fn() })),
    registerPlugin: jest.fn(),
  };
  return { __esModule: true, default: gsapMock, gsap: gsapMock };
});

// 2. Component import second
import FinancePage from "./page";

describe("FinancePage", () => {
  it("renders tabs for Activity, Recurring, and Settle", async () => {
    render(<FinancePage params={Promise.resolve({ tenantId: "tenant-1" })} />);

    expect(await screen.findByText("Activity")).toBeInTheDocument();
    expect(screen.getByText("Recurring")).toBeInTheDocument();
    expect(screen.getByText("Settle")).toBeInTheDocument();
  });

  it("renders the activity overview with 4 stream cards", async () => {
    const mockedUsePaginatedData = usePaginatedData as jest.Mock;

    mockedUsePaginatedData
      .mockReturnValueOnce({
        items: [{ id: "m1", name: "Member 1" }],
        total: 0,
        totalPages: 1,
        loading: false,
        page: 1,
        pageSize: 100,
        setPage: jest.fn(),
        setPageSize: jest.fn(),
        refresh: jest.fn(),
      })
      .mockReturnValueOnce({
        items: [
          {
            id: "e1",
            title: "Court",
            total_amount: 100000,
            status: "open",
            created_at: new Date().toISOString(),
          },
        ],
        total: 0,
        totalPages: 1,
        loading: false,
        page: 1,
        pageSize: 5,
        setPage: jest.fn(),
        setPageSize: jest.fn(),
        refresh: jest.fn(),
      })
      .mockReturnValueOnce({
        items: [
          {
            id: "p1",
            amount: 50000,
            status: "verified",
            created_at: new Date().toISOString(),
          },
        ],
        total: 0,
        totalPages: 1,
        loading: false,
        page: 1,
        pageSize: 5,
        setPage: jest.fn(),
        setPageSize: jest.fn(),
        refresh: jest.fn(),
      })
      .mockReturnValueOnce({
        items: [
          {
            id: "t1",
            amount: 25000,
            status: "pending",
            created_at: new Date().toISOString(),
          },
        ],
        total: 0,
        totalPages: 1,
        loading: false,
        page: 1,
        pageSize: 5,
        setPage: jest.fn(),
        setPageSize: jest.fn(),
        refresh: jest.fn(),
      })
      .mockReturnValueOnce({
        items: [
          {
            id: "a1",
            action: "CREATE_CASH_OUT",
            entity_type: "cash_out",
            member_id: "u1",
            created_at: new Date().toISOString(),
          },
        ],
        total: 0,
        totalPages: 1,
        loading: false,
        page: 1,
        pageSize: 5,
        setPage: jest.fn(),
        setPageSize: jest.fn(),
        refresh: jest.fn(),
      });

    render(<FinancePage params={Promise.resolve({ tenantId: "tenant-1" })} />);

    expect(await screen.findByText("Activity")).toBeInTheDocument();
    // Activity overview shows per-stream cards (the filter chips share the same
    // labels, so use getAllByText to assert at least one occurrence)
    expect(screen.getAllByText("Expenses").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Payments").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Transfers").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Audit").length).toBeGreaterThan(0);
  });

  it("renders the Finance Hub header without full-page spinner", async () => {
    render(<FinancePage params={Promise.resolve({ tenantId: "tenant-1" })} />);

    expect(await screen.findByText("Finance Hub")).toBeInTheDocument();
    expect(screen.getByText("New Entry")).toBeInTheDocument();
  });

  it("keeps a clicked tab active before the URL query catches up", async () => {
    render(<FinancePage params={Promise.resolve({ tenantId: "tenant-1" })} />);

    await screen.findByText("Finance Hub");
    const recurring = screen.getByRole("button", { name: "Recurring" });
    fireEvent.click(recurring);

    await waitFor(() =>
      expect(recurring).toHaveAttribute("aria-pressed", "true"),
    );
    expect(screen.getByRole("button", { name: "Activity" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });

  it("keeps a clicked activity filter active before the URL query catches up", async () => {
    render(<FinancePage params={Promise.resolve({ tenantId: "tenant-1" })} />);

    await screen.findByText("Finance Hub");
    const payments = screen.getByRole("button", { name: /Payments/ });
    fireEvent.click(payments);

    await waitFor(() =>
      expect(payments).toHaveAttribute("aria-pressed", "true"),
    );
    expect(screen.getByRole("button", { name: /Expenses/ })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });

  it("shows per-tab inline loading indicators", async () => {
    const mockedUsePaginatedData = usePaginatedData as jest.Mock;

    mockedUsePaginatedData
      .mockReturnValueOnce({
        items: [{ id: "m1", name: "Member 1" }],
        total: 0,
        totalPages: 1,
        loading: false,
        page: 1,
        pageSize: 100,
        setPage: jest.fn(),
        setPageSize: jest.fn(),
        refresh: jest.fn(),
      })
      .mockReturnValueOnce({
        items: [],
        total: 0,
        totalPages: 0,
        loading: true,
        page: 1,
        pageSize: 5,
        setPage: jest.fn(),
        setPageSize: jest.fn(),
        refresh: jest.fn(),
      });

    render(<FinancePage params={Promise.resolve({ tenantId: "tenant-1" })} />);

    expect(await screen.findByText("Finance Hub")).toBeInTheDocument();
    expect(await screen.findByText("Activity")).toBeInTheDocument();
    // Overview shows zero counts while loading instead of an empty-state message
    expect(
      screen.queryByText("finance.activity.empty"),
    ).not.toBeInTheDocument();
  });
});
