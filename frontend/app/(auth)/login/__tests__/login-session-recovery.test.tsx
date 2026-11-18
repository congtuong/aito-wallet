/**
 * A `?next=` visit means the server-side gate could not see a session
 * cookie. The stored session may still be valid, so the login page must
 * settle it first — recover without asking for a password, and never flash
 * the form while that check is in flight.
 */
import { beforeEach, describe, expect, it, jest } from "bun:test";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

const mockLogin = jest.fn();
const mockReplace = jest.fn();
const mockPush = jest.fn();

let mockUser: { id: string } | null = null;
let mockHasChecked = true;
let mockUnavailable = false;
const mockRetry = jest.fn();
let search = new URLSearchParams();

jest.mock("@/components/cash-out/context/auth", () => ({
  useAuth: () => ({
    login: mockLogin,
    user: mockUser,
    hasCheckedSession: mockHasChecked,
    sessionUnavailable: mockUnavailable,
    retrySession: mockRetry,
  }),
}));

jest.mock("@/lib/api", () => {
  class ApiError extends Error {
    status: number;
    constructor(status: number, message: string) {
      super(message);
      this.status = status;
    }
  }
  return { ApiError, setLogoutDestination: () => {} };
});

jest.mock("next/navigation", () => ({
  useRouter: () => ({
    replace: mockReplace,
    push: mockPush,
    refresh: jest.fn(),
  }),
  useSearchParams: () => search,
  usePathname: () => "/login",
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({ t: (key: string) => key, locale: "en" }),
}));

jest.mock("@/components/auth/ContinueWithGoogleButton", () => ({
  ContinueWithGoogleButton: () => null,
}));

import LoginPage from "../page";

function readCookie(name: string): string | null {
  const match = document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : null;
}

describe("login page session recovery", () => {
  beforeEach(() => {
    mockLogin.mockReset();
    mockReplace.mockReset();
    mockPush.mockReset();
    mockUser = null;
    mockHasChecked = true;
    mockUnavailable = false;
    mockRetry.mockReset();
    search = new URLSearchParams();
    localStorage.clear();
    document.cookie = "token=; path=/; Max-Age=0";
  });

  it("returns to ?next= when the stored session is still valid", async () => {
    search = new URLSearchParams("next=/t/abc/dashboard");
    mockUser = { id: "u1" };
    localStorage.setItem("accessToken", "stored-access");

    render(<LoginPage />);

    await waitFor(() => {
      expect(mockReplace).toHaveBeenCalledWith("/t/abc/dashboard");
    });
    // The target is server-gated: the cookie has to be back before the
    // navigation, or the middleware bounces straight back to /login.
    expect(readCookie("token")).toBe("stored-access");
  });

  it("holds the card instead of flashing the form while the session settles", () => {
    search = new URLSearchParams("next=/t/abc/dashboard");
    mockHasChecked = false;

    render(<LoginPage />);

    expect(screen.queryByLabelText("auth.field.email")).toBeNull();
    expect(document.querySelector('[role="status"]')).not.toBeNull();
    expect(mockReplace).not.toHaveBeenCalled();
  });

  it("shows the form when the session really is gone", () => {
    search = new URLSearchParams("next=/t/abc/dashboard");

    render(<LoginPage />);

    expect(screen.getByLabelText("auth.field.email")).toBeTruthy();
    expect(mockReplace).not.toHaveBeenCalled();
  });

  it("offers a retry — not a password form — when the API is unreachable", () => {
    search = new URLSearchParams("next=/t/abc/dashboard");
    mockUnavailable = true;

    render(<LoginPage />);

    expect(screen.queryByLabelText("auth.field.email")).toBeNull();
    fireEvent.click(screen.getByText("app.error.retry"));
    expect(mockRetry).toHaveBeenCalledTimes(1);
    expect(mockReplace).not.toHaveBeenCalled();
  });

  it("does not hijack a deliberate visit to /login", () => {
    mockUser = { id: "u1" };

    render(<LoginPage />);

    expect(screen.getByLabelText("auth.field.email")).toBeTruthy();
    expect(mockReplace).not.toHaveBeenCalled();
  });
});
