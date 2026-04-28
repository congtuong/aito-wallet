/** @jest-environment jsdom */
import { render, screen } from "@testing-library/react";
import DashboardPage from "./page";

// Mock dependencies
jest.mock("@/lib/api", () => ({
  tenantApi: { get: jest.fn().mockResolvedValue({ name: "Club" }) },
  memberApi: { list: jest.fn().mockResolvedValue([]) },
  cashOutApi: { list: jest.fn().mockResolvedValue([]) },
  formatVnd: (val: number) => `${val} VND`,
}));

// Mock Next.js hooks
jest.mock("react", () => {
  const actual = jest.requireActual("react");
  return {
    ...actual,
    use: (_promise: Promise<{ tenantId: string }>) => ({
      tenantId: "tenant-1",
    }),
  };
});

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
