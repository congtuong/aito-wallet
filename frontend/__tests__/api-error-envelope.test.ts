import { afterEach, describe, expect, test } from "bun:test";

import { agentsRequest, ApiError } from "../lib/api/http";

const originalFetch = globalThis.fetch;

afterEach(() => {
  globalThis.fetch = originalFetch;
});

function stubFetch(status: number, body: unknown) {
  globalThis.fetch = (async () =>
    new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    })) as unknown as typeof fetch;
}

async function rejection(): Promise<ApiError> {
  const error = await agentsRequest("/api/llm/config", {
    method: "PUT",
    body: "{}",
  }).catch((caught) => caught);
  expect(error).toBeInstanceOf(ApiError);
  return error as ApiError;
}

describe("agents API error envelope", () => {
  test("keeps code, message and field errors of an /api/llm/config 422", async () => {
    stubFetch(422, {
      ok: false,
      error: {
        code: "invalid_llm_fields",
        message: "Some provider fields are invalid.",
        fields: { api_key: "This field is required." },
      },
    });

    const error = await rejection();

    expect(error.status).toBe(422);
    expect(error.code).toBe("invalid_llm_fields");
    expect(error.message).toBe("Some provider fields are invalid.");
    expect(error.fields).toEqual({ api_key: "This field is required." });
  });

  test("maps a FastAPI validation list to field errors", async () => {
    stubFetch(422, {
      ok: false,
      error: {
        code: "validation_error",
        message: "Field required",
        fields: [{ loc: "body.provider", message: "Field required" }],
      },
    });

    const error = await rejection();

    expect(error.fields).toEqual({ provider: "Field required" });
  });
});
