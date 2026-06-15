jest.mock("@/lib/locale-context", () => ({
  useLocale: () => ({
    t: (key) => {
      const dict = {
        "dashboard.titleFallback": "Dashboard",
        "dashboard.heroSubtitle": "Welcome back",
        "dashboard.actions.splitExpense": "Split Expense",
        "dashboard.actions.recordTopup": "Top-up Member",
        "dashboard.actions.addMember": "Add Member",
        "dashboard.actions.settings": "Settings",
        "dashboard.attention.title": "Needs Attention",
        "dashboard.stats.groupBalance": "Group Balance",
        "dashboard.stats.activeMembers": "Active Members",
        "dashboard.stats.totalExpenses": "Total Expenses",
      };
      return dict[key] || key;
    },
    locale: "en",
  }),
}));
import { render, screen } from "@testing-library/react";

// 1. Mocks first
jest.mock("@/lib/api", () => ({
  tenantApi: { get: jest.fn().mockResolvedValue({ name: "Club" }) },
  memberApi: {
    list: jest
      .fn()
      .mockResolvedValue({
        items: [
          {
            id: "member-1",
            user_id: "user-1",
            tenant_id: "tenant-1",
            name: "Alice",
            role: "admin",
            balance: 1000,
            joined_at: "2024-01-01",
          },
        ],
      }),
  },
  cashOutApi: { list: jest.fn().mockResolvedValue({ items: [] }) },
  transferApi: { list: jest.fn().mockResolvedValue({ items: [] }) },
  reportApi: { summary: jest.fn().mockResolvedValue(null) },
  formatVnd: (val: number) => `${val} VND`,
}));

jest.mock("@/lib/quick-action-context", () => ({
  useQuickAction: () => ({ open: jest.fn() }),
}));

jest.mock("gsap", () => ({
  __esModule: true,
  default: {
    from: jest.fn(),
    fromTo: jest.fn(),
    context: jest.fn(() => ({ revert: jest.fn() })),
  },
}));

jest.mock("@/lib/auth", () => ({
  useAuth: () => ({ user: { id: "user-1" } }),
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

  it("displays the Attention section", async () => {
    render(
      <DashboardPage params={Promise.resolve({ tenantId: "tenant-1" })} />,
    );
    expect(await screen.findByText("Needs Attention")).toBeInTheDocument();
  });
});
