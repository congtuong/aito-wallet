import { describe, expect, it, beforeEach, jest } from "bun:test";

import { ApiError, request, unwrapEnvelope } from "@/lib/api/http";

const originalFetch = globalThis.fetch;
const POST: RequestInit = { method: "POST", body: "{}" };

function mockFetch(body: unknown, status = 200) {
  globalThis.fetch = jest.fn().mockResolvedValue(
    new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    }),
  );
}

describe("API envelope", () => {
  beforeEach(() => {
    globalThis.fetch = originalFetch;
    localStorage.clear();
  });

  it("returns the data member of a success envelope", async () => {
    mockFetch({ ok: true, data: { id: "t-1", name: "Club" } });

    await expect(request("/api/tenants", POST)).resolves.toEqual({
      id: "t-1",
      name: "Club",
    });
  });

  it("keeps a legacy unwrapped body working during a rollout", async () => {
    mockFetch({ id: "t-2" });

    await expect(request("/api/tenants/t-2", POST)).resolves.toEqual({ id: "t-2" });
  });

  it("turns a failure envelope into an ApiError carrying the code", async () => {
    mockFetch(
      {
        ok: false,
        error: { code: "email_taken", message: "email_taken" },
      },
      409,
    );

    const error = await request("/api/tenants", POST).catch((e) => e);

    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(409);
    // Existing call sites branch on `.message === "<code>"`.
    expect((error as ApiError).message).toBe("email_taken");
    expect((error as ApiError).code).toBe("email_taken");
  });

  it("surfaces the first field message of a validation failure", async () => {
    mockFetch(
      {
        ok: false,
        error: {
          code: "validation_error",
          message: "value is not a valid email address",
          fields: [{ loc: "body.email", message: "value is not a valid email address" }],
        },
      },
      422,
    );

    const error = (await request("/api/auth/login", POST).catch((e) => e)) as ApiError;

    expect(error.status).toBe(422);
    expect(error.message).toBe("value is not a valid email address");
    expect(error.code).toBe("validation_error");
  });

  it("does not mistake business data with an ok key for the envelope", () => {
    expect(unwrapEnvelope({ ok: true })).toEqual({ ok: true });
    expect(unwrapEnvelope({ ok: true, data: 1 })).toBe(1);
  });
});
