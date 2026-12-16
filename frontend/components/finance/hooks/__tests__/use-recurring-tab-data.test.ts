import { describe, expect, jest, test } from "bun:test";
import { renderHook, waitFor } from "@testing-library/react";

const listMock = jest.fn();

jest.mock("@/lib/api", () => ({
  recurringApi: {
    list: (...args: unknown[]) => listMock(...args),
  },
}));

import { useRecurringTabData } from "../use-recurring-tab-data";

describe("useRecurringTabData", () => {
  test("starts the list and summary-count queries on mount", async () => {
    listMock.mockImplementation(
      (_tenantId: string, page: number, pageSize: number, options?: { is_active?: boolean }) => {
        if (pageSize === 1) {
          return Promise.resolve({
            items: [],
            total: options?.is_active ? 1 : 2,
            page,
            page_size: pageSize,
            pages: 2,
          });
        }
        return Promise.resolve({
          items: [{ id: "r1" }],
          total: 1,
          page,
          page_size: pageSize,
          pages: 1,
        });
      },
    );

    const { result } = renderHook(() => useRecurringTabData("tenant-1"));

    await waitFor(() => {
      expect(result.current.recurring.loading).toBe(false);
    });
    await waitFor(() => {
      expect(result.current.counts).toEqual({ total: 2, active: 1 });
    });

    expect(result.current.recurring.items).toEqual([{ id: "r1" }]);
    expect(listMock).toHaveBeenCalledWith("tenant-1", 1, 10);
    expect(listMock).toHaveBeenCalledWith("tenant-1", 1, 1);
    expect(listMock).toHaveBeenCalledWith("tenant-1", 1, 1, {
      is_active: true,
    });
  });
});
