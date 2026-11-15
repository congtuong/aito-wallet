/**
 * Regression: the Google OAuth callback is a backend 302, so the SPA boots
 * with empty localStorage and only the `token` / `refresh_token` cookies.
 *
 * The provider used to read localStorage alone and then overwrite `token`
 * with an empty, expiring cookie — `/oauth-callback` saw no token and bounced
 * to `/login?error=oauth_failed`.
 */
import { describe, expect, it, beforeEach } from "bun:test";

import {
  clearSessionCookies,
  readInitialSession,
  syncTokenCookie,
} from "@/lib/session-bootstrap";

function readCookie(name: string): string | null {
  const match = document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : null;
}

function clearCookie(name: string) {
  document.cookie = `${name}=; path=/; Max-Age=0`;
}

describe("readInitialSession", () => {
  beforeEach(() => {
    localStorage.clear();
    clearCookie("token");
    clearCookie("refresh_token");
  });

  it("picks the session up from the OAuth callback cookies", () => {
    document.cookie = "token=oauth-access; path=/";
    document.cookie = "refresh_token=oauth-refresh; path=/";

    expect(readInitialSession()).toEqual({
      accessToken: "oauth-access",
      refreshToken: "oauth-refresh",
      hasSession: true,
    });
  });

  it("prefers localStorage when the password flow already wrote it", () => {
    localStorage.setItem("accessToken", "ls-access");
    localStorage.setItem("refreshToken", "ls-refresh");
    document.cookie = "token=stale-cookie; path=/";

    expect(readInitialSession()).toEqual({
      accessToken: "ls-access",
      refreshToken: "ls-refresh",
      hasSession: true,
    });
  });

  it("picks up localStorage when the cookie is already gone", () => {
    localStorage.setItem("accessToken", "ls-access");
    localStorage.setItem("refreshToken", "ls-refresh");

    expect(readInitialSession()).toEqual({
      accessToken: "ls-access",
      refreshToken: "ls-refresh",
      hasSession: true,
    });
  });

  it("reports no session when neither store has one", () => {
    expect(readInitialSession()).toEqual({
      accessToken: null,
      refreshToken: null,
      hasSession: false,
    });
  });
});

describe("syncTokenCookie", () => {
  beforeEach(() => {
    localStorage.clear();
    clearCookie("token");
  });

  it("keeps a cookie it did not set (the OAuth callback race)", () => {
    document.cookie = "token=from-backend; path=/";

    syncTokenCookie(null);

    expect(readCookie("token")).toBe("from-backend");
  });

  it("mirrors the in-memory token", () => {
    syncTokenCookie("state-token");

    expect(readCookie("token")).toBe("state-token");
  });

  it("never destroys a session it did not create", () => {
    document.cookie = "token=from-backend; path=/";

    syncTokenCookie(null);

    expect(readCookie("token")).toBe("from-backend");
  });
});

describe("clearSessionCookies", () => {
  it("removes both cookies on sign-out", () => {
    document.cookie = "token=a; path=/";
    document.cookie = "refresh_token=b; path=/";

    clearSessionCookies();

    expect(readCookie("token")).toBeNull();
    expect(readCookie("refresh_token")).toBeNull();
  });
});
