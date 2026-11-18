/**
 * The session transport: a stale access token must be swapped for a fresh
 * pair and the request replayed, a temporary refresh failure must never
 * destroy the stored session, and the gate cookie must outlive the browser.
 */
import { afterEach, beforeEach, describe, expect, it } from "bun:test";

import {
  ApiError,
  SESSION_COOKIE_MAX_AGE_SECONDS,
  request,
  sessionCookie,
} from "@/lib/api/http";

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function resetStorage() {
  localStorage.clear();
  document.cookie = "token=; path=/; Max-Age=0";
}

const realFetch = globalThis.fetch;

afterEach(() => {
  globalThis.fetch = realFetch;
  resetStorage();
});

describe("session cookie", () => {
  it("keeps the server-side gate alive past a browser restart", () => {
    expect(SESSION_COOKIE_MAX_AGE_SECONDS).toBe(60 * 60 * 24 * 30);
    expect(sessionCookie("jwt", false)).toBe(
      `token=jwt; path=/; Max-Age=${SESSION_COOKIE_MAX_AGE_SECONDS}; SameSite=Lax`,
    );
  });

  it("is Secure on https", () => {
    expect(sessionCookie("jwt", true)).toContain("; Secure");
  });
});

describe("refresh on 401", () => {
  beforeEach(resetStorage);

  it("mints a new pair, mirrors the cookie and replays the request", async () => {
    localStorage.setItem("accessToken", "expired-access");
    localStorage.setItem("refreshToken", "r1");

    const seen: Array<string | null> = [];
    globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const auth = new Headers(init?.headers).get("Authorization");
      seen.push(auth);

      if (url.endsWith("/api/auth/refresh")) {
        const body = JSON.parse(String(init?.body)) as { refresh_token: string };
        expect(body.refresh_token).toBe("r1");
        return json({
          ok: true,
          data: { access_token: "fresh-access", refresh_token: "r2" },
        });
      }
      if (auth === "Bearer expired-access") return json({}, 401);
      return json({ ok: true, data: { id: "u1" } });
    }) as typeof fetch;

    const me = await request<{ id: string }>("/api/auth/me?case=replay");

    expect(me.id).toBe("u1");
    expect(seen).toEqual([
      "Bearer expired-access",
      "Bearer expired-access",
      "Bearer fresh-access",
    ]);
    expect(localStorage.getItem("accessToken")).toBe("fresh-access");
    expect(localStorage.getItem("refreshToken")).toBe("r2");
    expect(document.cookie).toContain("token=fresh-access");
  });

  it("keeps the stored session when the refresh fails temporarily", async () => {
    localStorage.setItem("accessToken", "expired-access");
    localStorage.setItem("refreshToken", "r1");

    globalThis.fetch = (async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/auth/refresh")) return json({ detail: "boom" }, 503);
      return json({}, 401);
    }) as typeof fetch;

    await expect(request("/api/auth/me?case=temp-failure")).rejects.toBeInstanceOf(
      ApiError,
    );

    // A backend restart must not force a re-login.
    expect(localStorage.getItem("accessToken")).toBe("expired-access");
    expect(localStorage.getItem("refreshToken")).toBe("r1");
  });

  it("does not refresh a rejected sign-in attempt", async () => {
    localStorage.setItem("accessToken", "expired-access");
    localStorage.setItem("refreshToken", "r1");

    let calls = 0;
    globalThis.fetch = (async () => {
      calls += 1;
      return json({ detail: "pin_required" }, 401);
    }) as typeof fetch;

    await expect(
      request("/api/auth/ghost-login", { method: "POST", body: "{}" }),
    ).rejects.toMatchObject({ status: 401 });

    // The PIN was wrong; refreshing and replaying it would only ask again.
    expect(calls).toBe(1);
  });
});
