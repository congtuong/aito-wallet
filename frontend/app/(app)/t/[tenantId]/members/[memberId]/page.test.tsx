import { describe, it, expect, jest } from "bun:test";
import { Suspense } from "react";
import { render, screen } from "@testing-library/react";

import MemberDetailPage from "@/app/(app)/t/[tenantId]/members/[memberId]/page";
import type { MemberDetailData } from "@/components/members/hooks/use-member-detail-data";

// The page is a thin shell over the shared member-detail hook; mock the hook
// so this test exercises the page's ready branch instead of depending on
// which api module mock another test file registered first.
const loadedData: MemberDetailData = {
  member: {
    id: "m-1",
    tenant_id: "t-1",
    user_id: "user-1",
    name: "Alice",
    phone: "0900000000",
    email: "alice@example.com",
    balance: 0,
    remaining_debt: 0,
    credit: 0,
    incoming_credit: 0,
    role: "member",
    joined_at: "2026-01-01T00:00:00Z",
  },
  transfers: [],
  owed: [],
  owedBy: [],
  activity: [],
  events: [],
};

jest.mock("@/components/members/hooks/use-member-detail-data", () => ({
  useMemberDetailData: () => ({
    data: loadedData,
    loading: false,
    error: null,
  }),
}));

describe("MemberDetailPage", () => {
  it("renders the member dashboard once the data is loaded", async () => {
    const params = Promise.resolve({ tenantId: "t-1", memberId: "m-1" });

    render(
      <Suspense fallback={<div>loading</div>}>
        <MemberDetailPage params={params} />
      </Suspense>,
    );

    expect((await screen.findAllByText("Alice")).length).toBeGreaterThan(0);
    expect(await screen.findByTestId("member-overview")).toBeInTheDocument();
  });
});
