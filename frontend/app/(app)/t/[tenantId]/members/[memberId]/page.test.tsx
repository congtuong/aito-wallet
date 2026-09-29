import { describe, it, expect, jest, beforeEach } from "bun:test";
import { render, screen, waitFor } from "@testing-library/react";

jest.mock("next/navigation", () => ({
  useRouter: () => ({
    push: jest.fn(),
    replace: jest.fn(),
    prefetch: jest.fn(),
    back: jest.fn(),
    refresh: jest.fn(),
  }),
  useSearchParams: () => new URLSearchParams(),
  useParams: () => ({}),
  redirect: (url: string) => url,
  notFound: () => {},
}));

jest.mock("@/lib/api", () => ({
  memberApi: {
    getById: jest.fn().mockResolvedValue({
      id: "m-1",
      tenant_id: "t-1",
      user_id: null,
      name: "Alice",
      phone: "0900000000",
      balance: 0,
      remaining_debt: 0,
      credit: 0,
      role: "member",
      joined_at: "2026-01-01T00:00:00Z",
      has_pin: false,
    }),
  },
  activityApi: { list: jest.fn().mockResolvedValue({ items: [] }) },
  transferApi: { list: jest.fn().mockResolvedValue({ items: [] }) },
  eventApi: { list: jest.fn().mockResolvedValue({ items: [] }) },
  settlementApi: { debtPairs: jest.fn().mockResolvedValue([]) },
  formatVnd: (n: number) => `${n} ₫`,
}));

import MemberDetailPage from "../page";

describe("MemberDetailPage", () => {
  beforeEach(() => {
    // noop
  });

  it("renders the member name after the API call resolves", async () => {
    const params = Promise.resolve({ tenantId: "t-1", memberId: "m-1" });
    render(<MemberDetailPage params={params} />);
    await waitFor(() =>
      expect(
        screen.getByRole("heading", { name: "Alice" }),
      ).toBeInTheDocument(),
    );
  });
});
