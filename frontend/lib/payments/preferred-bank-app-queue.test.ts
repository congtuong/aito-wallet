import { describe, expect, it, jest } from "bun:test";

import { enqueuePreferredBankAppSave } from "./preferred-bank-app-queue";

async function flush() {
  // Let every queued promise chain settle without binding the test to time.
  for (let tick = 0; tick < 10; tick += 1) await Promise.resolve();
}

describe("preferred bank app queue", () => {
  it("serialises rapid changes and lets the latest value win", async () => {
    const first = Promise.withResolvers<{ preferred_bank_app: string | null }>();
    const second = Promise.withResolvers<{ preferred_bank_app: string | null }>();
    const send = jest
      .fn()
      .mockReturnValueOnce(first.promise)
      .mockReturnValueOnce(second.promise);
    const acks: Array<string | null> = [];

    enqueuePreferredBankAppSave("u-rapid", "mb", {
      acked: null,
      send,
      onAck: (value) => acks.push(value),
    });
    enqueuePreferredBankAppSave("u-rapid", "vcb", {
      acked: null,
      send,
      onAck: (value) => acks.push(value),
    });

    // Only the first write is in flight; the second waits behind it.
    expect(send.mock.calls).toEqual([["mb"]]);

    first.resolve({ preferred_bank_app: "mb" });
    await flush();
    expect(send.mock.calls).toEqual([["mb"], ["vcb"]]);

    second.resolve({ preferred_bank_app: "vcb" });
    await flush();
    expect(acks).toEqual(["mb", "vcb"]);
  });

  it("retries a rejected write once before acknowledging it", async () => {
    const send = jest
      .fn()
      .mockRejectedValueOnce(new Error("network"))
      .mockResolvedValueOnce({ preferred_bank_app: "mb" });
    const acks: Array<string | null> = [];

    enqueuePreferredBankAppSave("u-retry", "mb", {
      acked: null,
      send,
      onAck: (value) => acks.push(value),
    });
    await flush();
    await flush();

    expect(send).toHaveBeenCalledTimes(2);
    expect(acks).toEqual(["mb"]);
  });

  it("keeps the old default on a permanent failure and retries the same value later", async () => {
    const send = jest.fn().mockRejectedValue(new Error("down"));
    const acks: Array<string | null> = [];

    enqueuePreferredBankAppSave("u-fail", "mb", {
      acked: "vcb",
      send,
      onAck: (value) => acks.push(value),
    });
    await flush();
    await flush();

    expect(send).toHaveBeenCalledTimes(2);
    expect(acks).toEqual([]);

    // Re-picking the same value is not skipped by a stale optimistic default.
    send.mockResolvedValue({ preferred_bank_app: "mb" });
    enqueuePreferredBankAppSave("u-fail", "mb", {
      acked: "vcb",
      send,
      onAck: (value) => acks.push(value),
    });
    await flush();

    expect(acks).toEqual(["mb"]);
  });

  it("does not write when the value is already the saved default", async () => {
    const send = jest.fn();

    enqueuePreferredBankAppSave("u-same", "mb", {
      acked: "mb",
      send,
      onAck: () => {},
    });
    await flush();

    expect(send).not.toHaveBeenCalled();
  });
});
