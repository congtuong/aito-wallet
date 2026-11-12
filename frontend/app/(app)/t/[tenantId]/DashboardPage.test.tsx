jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key) => {
      const dict = {
        "dashboard.titleFallback": "Group Dashboard",
        "dashboard.greeting": "Hi Tester",
        "dashboard.heroSubtitle": "Your financial snapshot.",
        "dashboard.shareGroup": "Share Group",
        "dashboard.shareCopied": "Copied",
        "dashboard.actions.splitExpense": "Split Expense",
        "dashboard.actions.recordTopup": "Top-up Member",
        "dashboard.actions.addMember": "Add Member",
        "dashboard.actions.settings": "Settings",
        "dashboard.actions.instantRecording": "Instant",
        "dashboard.actions.paymentReceived": "Received",
        "dashboard.actions.newMember": "New",
        "dashboard.actions.manageGroup": "Manage",
        "dashboard.actions.sendP2P": "Send P2P",
        "dashboard.actions.directTransfer": "Direct",
        "dashboard.myPosition.title": "Your Position",
        "dashboard.myPosition.youOwe": "You owe",
        "dashboard.myPosition.youAreOwed": "You are owed",
        "dashboard.myPosition.allSettled": "You are all settled up.",
        "dashboard.myPosition.settleCta": "Settle up",
        "dashboard.myPosition.toReceive": "{{amount}} to receive",
        "dashboard.myPosition.toPay": "{{amount}} to pay",
        "dashboard.month.inflow": "This Month In",
        "dashboard.month.outflow": "This Month Out",
        "dashboard.month.net": "Net Flow",
        "dashboard.month.members": "Members",
        "dashboard.month.helperInflow": "Total payments",
        "dashboard.month.helperOutflow": "Total cash-outs",
        "dashboard.month.helperNet": "Inflow minus outflow",
        "dashboard.month.helperMembers": "Active members",
        "dashboard.queue.title": "For You",
        "dashboard.queue.empty": "Nothing needs your attention.",
        "dashboard.queue.pendingSettlement": "{{count}} pending settlement",
        "dashboard.queue.pendingTransfers": "{{count}} transfer",
        "dashboard.queue.upcomingRecurring": "{{count}} recurring due",
        "dashboard.queue.settleCta": "Review",
        "dashboard.queue.viewCta": "View",
        "dashboard.recent.title": "Recent Activity",
        "dashboard.recent.seeAll": "See All",
        "dashboard.recent.empty": "No recent activity.",
      };
      return dict[key] || key;
    },
    locale: "en",
  }),
}));
import { render, screen } from "@testing-library/react";

// 1. Mocks first
jest.mock("@/lib/api", () => {
  const member = {
    id: "member-1",
    user_id: "user-1",
    tenant_id: "tenant-1",
    name: "Alice",
    role: "admin",
    balance: 1000,
    remaining_debt: 0,
    credit: 1000,
    joined_at: "2024-01-01",
  };
  return {
    tenantApi: { get: jest.fn().mockResolvedValue({ name: "Club" }) },
    memberApi: {
      list: jest.fn().mockResolvedValue({ items: [member] }),
      listAll: jest.fn().mockResolvedValue([member]),
      me: jest.fn().mockResolvedValue(member),
      getById: jest.fn().mockResolvedValue(member),
    },
    cashOutApi: { list: jest.fn().mockResolvedValue({ items: [] }) },
    transferApi: {
      list: jest.fn().mockResolvedValue({ items: [] }),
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
    reportApi: {
      summary: jest.fn().mockResolvedValue({
        total_payments: 0,
        total_cash_outs: 0,
        total_transfers: 0,
        by_category: [],
      }),
    },
    recurringApi: { list: jest.fn().mockResolvedValue({ items: [] }) },
    formatVnd: (val: number) => `${val} VND`,
  };
});

jest.mock("@/components/parts/context/quick-action-context", () => ({
  useQuickAction: () => ({ open: jest.fn() }),
}));

jest.mock("gsap", () => {
  const tweenLike = { kill: jest.fn(), pause: jest.fn(), resume: jest.fn() };
  return {
    __esModule: true,
    default: {
      from: jest.fn(),
      fromTo: jest.fn(),
      to: jest.fn(() => tweenLike),
      set: jest.fn(),
      timeline: jest.fn(() => ({
        ...tweenLike,
        to: jest.fn(() => tweenLike),
        from: jest.fn(() => tweenLike),
        fromTo: jest.fn(() => tweenLike),
      })),
      context: jest.fn(() => ({ revert: jest.fn() })),
      // The reduced-motion helper opens a matchMedia context. The mock
      // mirrors the real module surface: `add` registers the setup without
      // running it, so no animation is ever executed in a test.
      matchMedia: jest.fn(() => ({ add: jest.fn(), revert: jest.fn() })),
    },
  };
});

jest.mock("@/components/cash-out/context/auth", () => ({
  useAuth: () => ({ user: { id: "user-1", name: "Tester One" } }),
}));

import * as ReactActual from "react";

jest.mock("react", () => {
  return {
    ...ReactActual,
    use: <T,>(promise: Promise<T> | T) => {
      if (promise && typeof (promise as Promise<T>).then === "function") {
        return { tenantId: "tenant-1" } as T;
      }
      return promise as T;
    },
  };
});

// 2. Component import second
import DashboardPage from "./dashboard/page";

describe("DashboardPage", () => {
  it("renders quick action buttons", async () => {
    render(
      <DashboardPage params={Promise.resolve({ tenantId: "tenant-1" })} />,
    );

    expect(await screen.findByText("Split Expense")).toBeInTheDocument();
    expect(await screen.findByText("Add Member")).toBeInTheDocument();
    expect(await screen.findByText("Top-up Member")).toBeInTheDocument();
  });

  it("displays the user's personal position", async () => {
    render(
      <DashboardPage params={Promise.resolve({ tenantId: "tenant-1" })} />,
    );
    expect(await screen.findByText("Your Position")).toBeInTheDocument();
    expect(await screen.findByText("You are owed")).toBeInTheDocument();
    expect(await screen.findByText("Settle up")).toBeInTheDocument();
  });

  it("displays the greeting with the user's first name", async () => {
    render(
      <DashboardPage params={Promise.resolve({ tenantId: "tenant-1" })} />,
    );
    expect(await screen.findByText("Hi Tester")).toBeInTheDocument();
  });

  it("displays This Month stats", async () => {
    render(
      <DashboardPage params={Promise.resolve({ tenantId: "tenant-1" })} />,
    );
    expect(await screen.findByText("This Month In")).toBeInTheDocument();
    expect(await screen.findByText("Net Flow")).toBeInTheDocument();
    expect(await screen.findByText("Members")).toBeInTheDocument();
  });

  it("displays Recent Activity section", async () => {
    render(
      <DashboardPage params={Promise.resolve({ tenantId: "tenant-1" })} />,
    );
    expect(await screen.findByText("Recent Activity")).toBeInTheDocument();
  });

  it("displays the action queue empty state", async () => {
    render(
      <DashboardPage params={Promise.resolve({ tenantId: "tenant-1" })} />,
    );
    expect(
      await screen.findByText("Nothing needs your attention."),
    ).toBeInTheDocument();
  });
});
