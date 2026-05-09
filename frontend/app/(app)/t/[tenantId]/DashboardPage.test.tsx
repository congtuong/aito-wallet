import "@/test-env";
import { render, screen } from "@testing-library/react";

// 1. Mocks first
jest.mock("@/lib/api", () => ({
  tenantApi: { get: jest.fn().mockResolvedValue({ name: "Club" }) },
  memberApi: { list: jest.fn().mockResolvedValue([]) },
  cashOutApi: { list: jest.fn().mockResolvedValue([]) },
  formatVnd: (val: number) => `${val} VND`,
}));

jest.mock("react", () => {
  const actual = require("react");
  return {
    ...actual,
    use: (_promise: Promise<{ tenantId: string }>) => ({
      tenantId: "tenant-1",
    }),
  };
});

// 2. Component import second
import DashboardPage from "./page";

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
