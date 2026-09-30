import { describe, it, expect, mock, beforeEach } from "bun:test";
import { Suspense } from "react";
import { render, screen, waitFor, act } from "@testing-library/react";

import { memberApi, settlementApi } from "@/lib/api";

describe("MemberDetailPage", () => {
  beforeEach(() => {
    // noop
  });

  it("renders the member name after the API call resolves", async () => {
    const getById = mock(() =>
      Promise.resolve({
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
    );
    (memberApi as unknown as { getById: typeof getById }).getById = getById;
    // The default proxy returns an empty object for non-list methods,
    // but `settlementApi.debtPairs` is consumed by MemberDetailTabs as an
    // array — return `[]` so .map() on the result stays safe.
    (
      settlementApi as unknown as { debtPairs: () => Promise<unknown[]> }
    ).debtPairs = () => Promise.resolve([]);

    const { default: MemberDetailPage } =
      await import("@/app/(app)/t/[tenantId]/members/[memberId]/page");
    const params = Promise.resolve({ tenantId: "t-1", memberId: "m-1" });
    await params;

    await act(async () => {
      render(
        <Suspense fallback={<div>loading</div>}>
          <MemberDetailPage params={params} />
        </Suspense>,
      );
    });
    await waitFor(
      () => {
        // MemberDetailHeader renders the member name and the Profile tab
        // also renders it inside the form, so multiple matches are normal.
        const matches = screen.getAllByText("Alice");
        expect(matches.length).toBeGreaterThan(0);
      },
      { timeout: 3000 },
    );
  });
});
