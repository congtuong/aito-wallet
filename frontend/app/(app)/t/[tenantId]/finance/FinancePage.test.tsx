/** @jest-environment jsdom */
import { render, screen } from "@testing-library/react";
import FinancePage from "./page";

// Mock dependencies
jest.mock("@/lib/api", () => ({
  cashOutApi: {
    list: jest.fn().mockResolvedValue([]),
  },
  paymentApi: {
    list: jest.fn().mockResolvedValue([]),
  },
  transferApi: {
    list: jest.fn().mockResolvedValue([]),
  },
  formatVnd: (val: number) => `${val} VND`,
}));

// Mock Next.js hooks
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: jest.fn() }),
  usePathname: () => "/t/tenant-1/finance",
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

describe("FinancePage", () => {
  it("renders tabs for Expenses, Payments, and History", async () => {
    render(<FinancePage params={Promise.resolve({ tenantId: "tenant-1" })} />);

    // Check for tab triggers
    expect(await screen.findByText("Expenses")).toBeInTheDocument();
    expect(await screen.findByText("Payments")).toBeInTheDocument();
    expect(await screen.findByText("Full History")).toBeInTheDocument();
  });
});
