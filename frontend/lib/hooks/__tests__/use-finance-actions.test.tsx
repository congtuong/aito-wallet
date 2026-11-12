/**
 * One in-flight flag per row.
 *
 * The hook used to keep a single `isProcessing` id: approving row A then row B
 * left B's button enabled again the moment A settled, so a second approve for
 * B went out while B was still running.
 */
import { describe, expect, test, jest } from "bun:test";
import { act, renderHook } from "@testing-library/react";

const deferred = () => {
  let resolve: () => void = () => {};
  const promise = new Promise<void>((r) => {
    resolve = r;
  });
  return { promise, resolve };
};

const approvePayment = jest.fn();
jest.mock("@/lib/api", () => ({
  paymentApi: {
    approvePayment: (...args: unknown[]) => approvePayment(...args),
    rejectPayment: jest.fn(),
    requestReview: jest.fn(),
  },
  transferApi: { delete: jest.fn() },
}));
jest.mock("sonner", () => ({ toast: { success: jest.fn(), error: jest.fn() } }));

import { useFinanceActions } from "../use-finance-actions";

const t = (key: string) => key;

describe("useFinanceActions", () => {
  test("a second row keeps its own in-flight flag when the first settles", async () => {
    const first = deferred();
    const second = deferred();
    approvePayment
      .mockImplementationOnce(() => first.promise)
      .mockImplementationOnce(() => second.promise);

    const { result } = renderHook(() =>
      useFinanceActions({
        tenantId: "t1",
        transfers: [],
        payments: [],
        refresh: () => {},
        t,
      }),
    );

    act(() => {
      void result.current.approve("row-a");
      void result.current.approve("row-b");
    });

    expect(result.current.isProcessing("row-a")).toBe(true);
    expect(result.current.isProcessing("row-b")).toBe(true);

    await act(async () => {
      first.resolve();
      await first.promise;
    });

    // A is done; B is still running and must stay disabled.
    expect(result.current.isProcessing("row-a")).toBe(false);
    expect(result.current.isProcessing("row-b")).toBe(true);

    await act(async () => {
      second.resolve();
      await second.promise;
    });
    expect(result.current.isProcessing("row-b")).toBe(false);
  });

  test("the same row cannot be started twice", async () => {
    const pending = deferred();
    approvePayment.mockClear();
    approvePayment.mockImplementationOnce(() => pending.promise);

    const { result } = renderHook(() =>
      useFinanceActions({
        tenantId: "t1",
        transfers: [],
        payments: [],
        refresh: () => {},
        t,
      }),
    );

    act(() => {
      void result.current.approve("row-a");
      void result.current.approve("row-a");
    });

    expect(approvePayment).toHaveBeenCalledTimes(1);

    await act(async () => {
      pending.resolve();
      await pending.promise;
    });
  });
});
