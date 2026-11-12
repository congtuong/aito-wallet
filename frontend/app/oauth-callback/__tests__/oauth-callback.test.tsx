/**
 * The callback consumes a one-time handoff (backend 302 cookies) and must:
 *  - survive React StrictMode replaying the effect (the first run may expire
 *    the refresh cookie before the second reads it);
 *  - leave the `token` cookie alone, because middleware and session-bootstrap
 *    use it as the session cookie.
 */
import { describe, expect, test, jest, beforeEach } from "bun:test";
import { StrictMode } from "react";
import { render, waitFor } from "@testing-library/react";

const replace = jest.fn();
const saveSession = jest.fn(async () => {});

jest.mock("next/navigation", () => ({
  useRouter: () => ({ replace, refresh: jest.fn() }),
  useSearchParams: () =>
    new URLSearchParams(
      "user_id=user-1&tenant_id=tenant-1&name=An&email=an@example.com",
    ),
}));

jest.mock("@/components/cash-out/context/auth", () => ({
  useAuth: () => ({ saveSession }),
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({ t: (key: string) => key }),
}));

import { OAuthCallbackInner } from "../page";

function clearCookies() {
  for (const name of ["token", "refresh_token"]) {
    document.cookie = `${name}=; Max-Age=0; path=/`;
  }
}

describe("OAuth callback", () => {
  beforeEach(() => {
    replace.mockClear();
    saveSession.mockClear();
    clearCookies();
  });

  test("StrictMode replay still signs in and lands on the tenant route", async () => {
    document.cookie = "token=access-abc; path=/";
    document.cookie = "refresh_token=refresh-xyz; path=/";

    render(
      <StrictMode>
        <OAuthCallbackInner />
      </StrictMode>,
    );

    await waitFor(() =>
      expect(replace).toHaveBeenCalledWith("/t/tenant-1/telegram-link"),
    );
    expect(replace).not.toHaveBeenCalledWith(
      expect.stringContaining("oauth_failed"),
    );
    // StrictMode runs the effect twice; the cached handoff keeps both alive.
    expect(saveSession).toHaveBeenCalledTimes(2);

    // The session cookie survives (middleware + bootstrap read it)…
    expect(document.cookie).toContain("token=access-abc");
    // …and the refresh handoff copy is expired once the session is stored.
    expect(document.cookie).not.toContain("refresh_token=refresh-xyz");
  });

  test("a missing handoff still redirects to the login error", async () => {
    render(
      <StrictMode>
        <OAuthCallbackInner />
      </StrictMode>,
    );

    await waitFor(() =>
      expect(replace).toHaveBeenCalledWith("/login?error=oauth_failed"),
    );
    expect(saveSession).not.toHaveBeenCalled();
  });
});
