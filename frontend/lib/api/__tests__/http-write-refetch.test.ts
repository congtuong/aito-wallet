import { afterEach, beforeEach, describe, expect, it, jest } from "bun:test";

import { request } from "@/lib/api/http";

const originalFetch = globalThis.fetch;

function deferred<T>() {
  return Promise.withResolvers<T>();
}

function envelope(value: unknown) {
  return new Response(JSON.stringify({ ok: true, data: value }), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

describe("GET after a write", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("accessToken", "test-token");
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
  });

  it("starts a fresh GET instead of joining one that predates the write", async () => {
    const oldGet = deferred<Response>();
    const write = deferred<Response>();
    const freshGet = deferred<Response>();
    const calls: string[] = [];

    globalThis.fetch = jest.fn(
      (input: RequestInfo | URL, init?: RequestInit) => {
        const method = (init?.method ?? "GET").toUpperCase();
        calls.push(`${method} ${String(input)}`);
        if (method === "POST") return write.promise;
        return calls.filter((call) => call.startsWith("GET")).length === 1
          ? oldGet.promise
          : freshGet.promise;
      },
    ) as unknown as typeof fetch;

    const before = request<{ value: string }>("/api/refetch-probe/items");
    const written = request<void>("/api/refetch-probe/items", {
      method: "POST",
      body: "{}",
    });

    write.resolve(new Response(null, { status: 204 }));
    await written;

    const after = request<{ value: string }>("/api/refetch-probe/items");
    // The pre-write GET is still pending. If the post-write caller joined it,
    // no third request would start.
    expect(calls).toEqual([
      "GET /api/refetch-probe/items",
      "POST /api/refetch-probe/items",
      "GET /api/refetch-probe/items",
    ]);

    freshGet.resolve(envelope({ value: "new" }));
    await expect(after).resolves.toEqual({ value: "new" });

    // The stale request landing last must not overwrite the fresh cache.
    oldGet.resolve(envelope({ value: "old" }));
    await expect(before).resolves.toEqual({ value: "old" });

    await expect(
      request<{ value: string }>("/api/refetch-probe/items"),
    ).resolves.toEqual({ value: "new" });
    expect(calls).toHaveLength(3);
  });
});
