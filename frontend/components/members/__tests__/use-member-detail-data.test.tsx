import { describe, expect, it, jest } from "bun:test";
import { renderHook, waitFor } from "@testing-library/react";

import type { TransferResponse } from "@/components/transactions/types/transfer";

const MEMBER_ID = "m-1";

function transfer(overrides: Partial<TransferResponse>): TransferResponse {
    return {
        id: "t",
        tenant_id: "t-1",
        from_member_id: MEMBER_ID,
        to_member_id: "other",
        amount: 10_000,
        paid_amount: 0,
        remaining_amount: 10_000,
        created_by: MEMBER_ID,
        status: "pending",
        settlement_method: "manual",
        created_at: new Date().toISOString(),
        ...overrides,
    };
}

function threeMonthsAgo(): string {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth() - 3, 10, 12).toISOString();
}

const member = {
    id: MEMBER_ID,
    tenant_id: "t-1",
    user_id: null,
    name: "Alice",
    balance: 0,
    remaining_debt: 0,
    credit: 0,
    incoming_credit: 0,
    role: "member",
    joined_at: "2026-01-01T00:00:00Z",
};

const mockGetById = jest.fn().mockResolvedValue(member);
const mockAllPairs = jest.fn().mockResolvedValue({ owed: [], owed_by: [] });
const mockActivity = jest.fn().mockResolvedValue({ items: [] });
const mockEvents = jest.fn().mockResolvedValue({ items: [] });

// 100 newer receive-side rows, then the unpaid payer-side transfer from three
// months ago. The endpoint returns the whole window, not its first page; a
// page-1 sample would drop this row from the charts while the KPI totals
// (server-aggregated pairs) still counted it.
const olderInWindow = transfer({
    id: "old-in-window",
    amount: 50_000,
    remaining_amount: 50_000,
    created_at: threeMonthsAgo(),
});

const mockMemberHistory = jest.fn().mockResolvedValue([
    ...Array.from({ length: 100 }, (_, index) =>
        transfer({
            id: `in-${index}`,
            from_member_id: "other",
            to_member_id: MEMBER_ID,
            status: "completed",
        }),
    ),
    olderInWindow,
]);

jest.mock("@/lib/api", () => ({
    memberApi: { getById: mockGetById },
    transferApi: { memberHistory: mockMemberHistory },
    settlementApi: { allPairs: mockAllPairs },
    activityApi: { list: mockActivity },
    eventApi: { list: mockEvents },
}));

import { useMemberDetailData } from "../hooks/use-member-detail-data";
import { buildMonthlyFlow } from "../parts/member-overview";

describe("useMemberDetailData", () => {
    it("keeps an in-window transfer older than 100 newer rows in the chart totals", async () => {
        const { result } = renderHook(() =>
            useMemberDetailData("t-1", MEMBER_ID),
        );

        await waitFor(
            () => {
                expect(result.current.data.transfers.length).toBe(101);
            },
            { timeout: 3000 },
        );

        expect(mockMemberHistory).toHaveBeenCalledWith("t-1", MEMBER_ID);

        const flow = buildMonthlyFlow(result.current.data.transfers, MEMBER_ID);
        expect(flow.reduce((sum, datum) => sum + datum.incurred, 0)).toBe(
            50_000,
        );
    });
});
