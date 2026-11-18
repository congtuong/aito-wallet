/**
 * A cold start while the API is unreachable must not be treated as "signed
 * out": the route guard only redirects on a settled anonymous session, and
 * the retry path goes back through `checking` rather than flashing the login
 * page. This drives the real provider against the same `sessionView` the
 * app layout uses.
 *
 * Imported from `auth-provider` directly: `auth.tsx` is the public re-export
 * and the test preload replaces it with a `useAuth` stub.
 */
import { beforeEach, describe, expect, it, jest } from "bun:test";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

const mockMe = jest.fn();

jest.mock("@/lib/api", () => {
  class MockApiError extends Error {
    status: number;
    constructor(status: number, message: string) {
      super(message);
      this.status = status;
    }
  }
  return { ApiError: MockApiError, authApi: { me: mockMe } };
});

import { AuthProvider, useAuth } from "../auth-provider";
import { ApiError } from "@/lib/api";
import { sessionView } from "@/lib/helpers/session-view";

const user = { id: "u1", email: "a@example.com", name: "An" };

function Probe() {
  const auth = useAuth();
  return (
    <div>
      <span data-testid="view">
        {sessionView({
          hasCheckedSession: auth.hasCheckedSession,
          sessionUnavailable: auth.sessionUnavailable,
          user: auth.user,
        })}
      </span>
      <button type="button" onClick={auth.retrySession}>
        retry
      </button>
      <span data-testid="pref">{auth.user?.preferred_bank_app ?? "none"}</span>
      <button
        type="button"
        onClick={() => auth.setPreferredBankApp("mb")}
      >
        prefer
      </button>
    </div>
  );
}

describe("auth provider session recovery", () => {
  beforeEach(() => {
    mockMe.mockReset();
    localStorage.clear();
    document.cookie = "token=; path=/; Max-Age=0";
  });

  it("keeps the tokens and shows retry when the API is down", async () => {
    localStorage.setItem("accessToken", "stored-access");
    localStorage.setItem("refreshToken", "stored-refresh");
    mockMe.mockRejectedValueOnce(new ApiError(503, "unavailable"));

    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );

    await waitFor(() =>
      expect(screen.getByTestId("view").textContent).toBe("unavailable"),
    );
    expect(localStorage.getItem("accessToken")).toBe("stored-access");
    expect(localStorage.getItem("refreshToken")).toBe("stored-refresh");
  });

  it("retries in place and ends authenticated without passing through anonymous", async () => {
    localStorage.setItem("accessToken", "stored-access");
    localStorage.setItem("refreshToken", "stored-refresh");
    mockMe.mockRejectedValueOnce(new ApiError(503, "unavailable"));

    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );
    await waitFor(() =>
      expect(screen.getByTestId("view").textContent).toBe("unavailable"),
    );

    const pending = Promise.withResolvers<typeof user>();
    mockMe.mockReturnValueOnce(pending.promise);

    fireEvent.click(screen.getByText("retry"));
    // The retry is a fresh check: the guard sees "checking", never
    // "anonymous", so it cannot bounce the reader to /login mid-retry.
    await waitFor(() =>
      expect(screen.getByTestId("view").textContent).toBe("checking"),
    );

    pending.resolve(user);
    await waitFor(() =>
      expect(screen.getByTestId("view").textContent).toBe("authenticated"),
    );
  });

  it("clears the session only when the API says the pair is invalid", async () => {
    localStorage.setItem("accessToken", "stored-access");
    localStorage.setItem("refreshToken", "stored-refresh");
    mockMe.mockRejectedValueOnce(new ApiError(401, "invalid token"));

    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );

    await waitFor(() =>
      expect(screen.getByTestId("view").textContent).toBe("anonymous"),
    );
    expect(localStorage.getItem("accessToken")).toBeNull();
    expect(localStorage.getItem("refreshToken")).toBeNull();
  });

  it("updates the saved app in the session without refetching /me", async () => {
    localStorage.setItem("accessToken", "stored-access");
    localStorage.setItem("refreshToken", "stored-refresh");
    mockMe.mockResolvedValueOnce({ ...user, preferred_bank_app: null });

    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );
    await waitFor(() =>
      expect(screen.getByTestId("view").textContent).toBe("authenticated"),
    );
    expect(screen.getByTestId("pref").textContent).toBe("none");

    fireEvent.click(screen.getByText("prefer"));

    await waitFor(() => expect(screen.getByTestId("pref").textContent).toBe("mb"));
    // The profile save is the source of this change: no extra /me call.
    expect(mockMe).toHaveBeenCalledTimes(1);
  });
});
