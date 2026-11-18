import { describe, expect, it } from "bun:test";
import { NextRequest } from "next/server";

import { middleware } from "../middleware";

/**
 * The middleware gate is edge-layer routing: it decides whether an
 * anonymous visitor may see a page at all. The guest (PIN) flow depends
 * on two paths staying open without a `token` cookie — the share
 * landing and the PIN sign-in page that mints the session.
 */
function request(path: string, token?: string) {
  const headers = new Headers();
  if (token) headers.set("cookie", `token=${token}`);
  return new NextRequest(`http://localhost${path}`, { headers });
}

function isRedirected(response: Response): boolean {
  return response.headers.get("location") !== null;
}

describe("middleware — auth gate", () => {
  it("lets an anonymous visitor reach the share landing", () => {
    const response = middleware(request("/t/abc/share"));
    expect(isRedirected(response)).toBe(false);
  });

  it("lets an anonymous visitor reach the PIN sign-in page", () => {
    const response = middleware(request("/t/abc/share/pin"));
    expect(isRedirected(response)).toBe(false);
  });

  it("redirects an anonymous visitor away from the tenant app", () => {
    const response = middleware(request("/t/abc/dashboard"));
    expect(isRedirected(response)).toBe(true);
    expect(response.headers.get("location")).toContain("/login");
  });

  it("redirects an anonymous visitor away from the profile page", () => {
    const response = middleware(request("/profile"));
    expect(isRedirected(response)).toBe(true);
    expect(response.headers.get("location")).toContain("/login");
  });

  it("admits a request that carries a token cookie", () => {
    const response = middleware(request("/t/abc/dashboard", "a-token"));
    expect(isRedirected(response)).toBe(false);
  });

  it("keeps the share landing open even with a trailing slash", () => {
    const response = middleware(request("/t/abc/share/"));
    expect(isRedirected(response)).toBe(false);
  });

  it("keeps the marketing landing for an anonymous visitor", () => {
    const response = middleware(request("/"));
    expect(isRedirected(response)).toBe(false);
  });

  it("sends a signed-in visitor from the marketing page to the group picker", () => {
    const response = middleware(request("/", "a-token"));
    expect(isRedirected(response)).toBe(true);
    expect(response.headers.get("location")).toContain("/t/new");
  });

  it("keeps the bank-app return landing open for anonymous visitors", () => {
    // The banking app opens this after a transfer; it must not bounce to
    // /login before the person can read the "back to CourtPay" step.
    expect(isRedirected(middleware(request("/bank-return")))).toBe(false);
  });
});
