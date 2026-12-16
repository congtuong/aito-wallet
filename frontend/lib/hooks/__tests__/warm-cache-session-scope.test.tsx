import { beforeEach, describe, expect, jest, test } from "bun:test";
import { act, renderHook, waitFor } from "@testing-library/react";

const tenantGet = jest.fn();
const memberListAll = jest.fn();
const memberMe = jest.fn();
const memberGetById = jest.fn();
const cashOutList = jest.fn();
const transferList = jest.fn();
const reportSummary = jest.fn();
const debtSummary = jest.fn();
const recurringList = jest.fn();

jest.mock("@/lib/api", () => ({
  tenantApi: { get: (...args: unknown[]) => tenantGet(...args) },
  memberApi: {
    me: (...args: unknown[]) => memberMe(...args),
    getById: (...args: unknown[]) => memberGetById(...args),
    listAll: (...args: unknown[]) => memberListAll(...args),
  },
  cashOutApi: { list: (...args: unknown[]) => cashOutList(...args) },
  transferApi: {
    list: (...args: unknown[]) => transferList(...args),
    debtSummary: (...args: unknown[]) => debtSummary(...args),
  },
  reportApi: { summary: (...args: unknown[]) => reportSummary(...args) },
  recurringApi: { list: (...args: unknown[]) => recurringList(...args) },
}));

import { useCurrentTenantMemberState } from "../use-current-tenant-member";
import { useTenantDashboardData } from "../use-tenant-dashboard-data";

const T = "tenant-1";
const T_MEMBER_RACE = "tenant-member-race";
const T_MEMBER_REFRESH = "tenant-member-refresh";
const T_DASHBOARD_REFRESH = "tenant-dashboard-refresh";
const memberA = {
  id: "member-a",
  tenant_id: T,
  user_id: "user-a",
  name: "Alice",
  phone: "0900000001",
  email: "alice@example.com",
  balance: 50000,
  remaining_debt: 50000,
  credit: 0,
  incoming_credit: 0,
  role: "owner",
  joined_at: "2024-01-01",
  has_pin: false,
};
const memberB = {
  ...memberA,
  id: "member-b",
  user_id: "user-b",
  name: "Bob",
  balance: -20000,
  remaining_debt: 0,
  credit: 20000,
  incoming_credit: 20000,
  role: "member",
};
const tenant = {
  id: T,
  name: "Test Club",
  has_pin: false,
  invite_code: "abc",
  created_at: "2024-01-01",
};
const emptyPage = (size: number) => ({
  items: [],
  total: 0,
  page: 1,
  page_size: size,
  pages: 0,
});

const token = () => localStorage.getItem("accessToken");

beforeEach(() => {
  localStorage.clear();
  localStorage.setItem("accessToken", "token-a");
  jest.clearAllMocks();

  tenantGet.mockImplementation(async () => tenant);
  memberListAll.mockImplementation(async () =>
    token() === "token-b" ? [memberB] : [memberA],
  );
  cashOutList.mockImplementation(async () => emptyPage(5));
  transferList.mockImplementation(async () => emptyPage(1));
  reportSummary.mockImplementation(async () => ({
    total_payments: 0,
    total_cash_outs: 0,
    total_transfers: 0,
    pending_cash_outs_count: 0,
    pending_cash_outs_amount: 0,
    by_category: [],
  }));
  debtSummary.mockImplementation(async () => ({
    total_pending_amount: 0,
    total_remaining_amount: 0,
    pending_count: 0,
    progressing_count: 0,
    partially_paid_count: 0,
    my_pending_amount: 0,
    my_remaining_amount: 0,
    my_credit: 0,
  }));
  recurringList.mockImplementation(async () => ({ items: [] }));
  memberMe.mockImplementation(async () =>
    token() === "token-b"
      ? { id: "member-b", role: "member", name: "Bob" }
      : { id: "member-a", role: "owner", name: "Alice" },
  );
  memberGetById.mockImplementation(async (_tenantId: unknown, id: unknown) =>
    id === "member-b" ? memberB : memberA,
  );
});

describe("warm caches are scoped to the authenticated session", () => {
  test("current member cache is not reused when the same tenant remounts under a new token", async () => {
    const first = renderHook(() => useCurrentTenantMemberState(T));
    await waitFor(() => expect(first.result.current.loading).toBe(false));
    expect(first.result.current.member?.id).toBe("member-a");
    first.unmount();

    localStorage.setItem("accessToken", "token-b");
    const pendingMe = Promise.withResolvers<{
      id: string;
      role: string;
      name: string;
    }>();
    memberMe.mockImplementationOnce(() => pendingMe.promise);

    const second = renderHook(() => useCurrentTenantMemberState(T));
    expect(second.result.current.loading).toBe(true);
    expect(second.result.current.member).toBeNull();

    await act(async () => {
      pendingMe.resolve({ id: "member-b", role: "member", name: "Bob" });
    });
    await waitFor(() =>
      expect(second.result.current.member?.id).toBe("member-b"),
    );
  });

  test("dashboard cache is not reused when the same tenant remounts under a new token", async () => {
    const first = renderHook(() => useTenantDashboardData(T));
    await waitFor(() => expect(first.result.current.isLoading).toBe(false));
    expect(first.result.current.members.map((m) => m.id)).toEqual(["member-a"]);
    first.unmount();

    localStorage.setItem("accessToken", "token-b");
    const pendingList = Promise.withResolvers<Array<typeof memberA>>();
    memberListAll.mockImplementationOnce(() => pendingList.promise);

    const second = renderHook(() => useTenantDashboardData(T));
    expect(second.result.current.isLoading).toBe(true);
    expect(second.result.current.members).toEqual([]);

    await act(async () => {
      pendingList.resolve([memberB]);
    });
    await waitFor(() => expect(second.result.current.isLoading).toBe(false));
    expect(second.result.current.members.map((m) => m.id)).toEqual(["member-b"]);
  });

  test("member hook recovers when the transport rotates the token during its initial fetch", async () => {
    memberMe.mockImplementationOnce(async () => {
      localStorage.setItem("accessToken", "token-b");
      window.dispatchEvent(new Event("auth-token-updated"));
      return { id: "member-b", role: "member", name: "Bob" };
    });

    const hook = renderHook(() =>
      useCurrentTenantMemberState(T_MEMBER_REFRESH),
    );
    expect(hook.result.current.loading).toBe(true);

    await waitFor(() => expect(hook.result.current.loading).toBe(false));
    expect(hook.result.current.member?.id).toBe("member-b");
    expect(hook.result.current.member?.role).toBe("member");
    expect(memberMe.mock.calls.length).toBeGreaterThanOrEqual(2);
  });

  test("dashboard hook recovers when the transport rotates the token during its initial fetch", async () => {
    tenantGet.mockImplementationOnce(async () => {
      localStorage.setItem("accessToken", "token-b");
      window.dispatchEvent(new Event("auth-token-updated"));
      return { ...tenant, id: T_DASHBOARD_REFRESH };
    });

    const hook = renderHook(() =>
      useTenantDashboardData(T_DASHBOARD_REFRESH),
    );
    expect(hook.result.current.isLoading).toBe(true);

    await waitFor(() => expect(hook.result.current.isLoading).toBe(false));
    expect(hook.result.current.members.map((m) => m.id)).toEqual(["member-b"]);
  });

  test("a member response that lands after the token changes is discarded", async () => {
    const pendingMe = Promise.withResolvers<{
      id: string;
      role: string;
      name: string;
    }>();
    memberMe.mockImplementationOnce(() => pendingMe.promise);

    const hook = renderHook(() => useCurrentTenantMemberState(T_MEMBER_RACE));
    localStorage.setItem("accessToken", "token-b");
    await act(async () => {
      pendingMe.resolve({ id: "member-a", role: "owner", name: "Alice" });
    });

    expect(hook.result.current.member).toBeNull();
    expect(hook.result.current.loading).toBe(true);
    expect(memberGetById).not.toHaveBeenCalled();
  });
});
