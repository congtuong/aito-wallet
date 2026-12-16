import { describe, expect, jest, test } from "bun:test";
import { act, renderHook, waitFor } from "@testing-library/react";

import type {
  NetDebtPair,
  SettlementBatchResponse,
} from "@/components/members/types/settlement";

const listMock = jest.fn();
const simplifiedMock = jest.fn();

jest.mock("@/lib/api", () => ({
  settlementApi: {
    list: (...args: unknown[]) => listMock(...args),
    simplified: (...args: unknown[]) => simplifiedMock(...args),
  },
}));

import { useSettlementTabData } from "../use-settlement-tab-data";

const PAIR = {
  from_member_id: "me",
  to_member_id: "other",
  from_member_name: "Alice",
  to_member_name: "Bob",
  net_amount: 300000,
} as NetDebtPair;

const BATCH = {
  id: "s1",
  status: "pending",
  from_member_id: "me",
} as SettlementBatchResponse;

describe("useSettlementTabData", () => {
  test("keeps simplified debts when the settlement batch list fails", async () => {
    listMock.mockRejectedValueOnce(new Error("batches down"));
    simplifiedMock.mockResolvedValueOnce([PAIR]);

    const { result } = renderHook(() =>
      useSettlementTabData("tenant-1", "me"),
    );

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });

    expect(result.current.failed).toBe(true);
    expect(result.current.pairs).toEqual([PAIR]);
    expect(result.current.batches).toBeNull();
  });

  test("keeps last same-scope values when a refresh fails", async () => {
    listMock.mockResolvedValueOnce([BATCH]);
    simplifiedMock.mockResolvedValueOnce([PAIR]);

    const { result } = renderHook(() =>
      useSettlementTabData("tenant-1", "me"),
    );

    await waitFor(() => {
      expect(result.current.loading).toBe(false);
    });
    expect(result.current.pairs).toEqual([PAIR]);
    expect(result.current.batches).toEqual([BATCH]);

    listMock.mockRejectedValueOnce(new Error("batches down"));
    simplifiedMock.mockRejectedValueOnce(new Error("debts down"));
    act(() => {
      result.current.refresh();
    });

    await waitFor(() => {
      expect(result.current.failed).toBe(true);
    });

    expect(result.current.loading).toBe(false);
    expect(result.current.pairs).toEqual([PAIR]);
    expect(result.current.batches).toEqual([BATCH]);
  });
});
