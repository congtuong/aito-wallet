import { describe, expect, it, jest, beforeEach } from "bun:test";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

const mockLogin = jest.fn();

jest.mock("@/components/cash-out/context/auth", () => ({
  useAuth: () => ({ login: mockLogin }),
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

const mockRouterPush = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockRouterPush, refresh: jest.fn() }),
  useSearchParams: () => new URLSearchParams(),
  usePathname: () => "/login",
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => key,
    locale: "en",
  }),
}));

jest.mock("@/components/auth/ContinueWithGoogleButton", () => ({
  ContinueWithGoogleButton: () => null,
}));

import LoginPage from "../page";
import { ApiError } from "@/lib/api";
import {
  getPendingVerification,
  clearPendingVerification,
} from "@/lib/context/storage";

async function fillAndSubmit(email = "Unverified@Example.com") {
  fireEvent.change(screen.getByLabelText("auth.field.email"), {
    target: { value: email },
  });
  fireEvent.change(screen.getByLabelText("auth.field.password"), {
    target: { value: "realpass123" },
  });
  fireEvent.click(screen.getByRole("button", { name: "auth.action.login" }));
}

describe("login with an unverified account", () => {
  beforeEach(() => {
    mockLogin.mockReset();
    mockRouterPush.mockReset();
    clearPendingVerification();
  });

  it("forwards the person to the verification step with the password in hand", async () => {
    mockLogin.mockRejectedValueOnce(new ApiError(403, "email_not_verified"));

    render(<LoginPage />);
    await fillAndSubmit("Unverified@Example.com");

    await waitFor(() => {
      expect(mockRouterPush).toHaveBeenCalledWith(
        "/verify-email?email=Unverified%40Example.com",
      );
    });
    // Claiming the code writes the real password hash, so the password
    // must survive the redirect.
    const pending = getPendingVerification("unverified@example.com");
    expect(pending?.password).toBe("realpass123");
  });

  it("keeps a Google-created account on the form instead of asking for a code", async () => {
    mockLogin.mockRejectedValueOnce(new ApiError(403, "password_not_set"));

    render(<LoginPage />);
    await fillAndSubmit("oauth-only@example.com");

    await waitFor(() => expect(mockLogin).toHaveBeenCalled());
    // There is no code to claim: routing to /verify-email would be a dead end.
    expect(mockRouterPush).not.toHaveBeenCalled();
    expect(getPendingVerification("oauth-only@example.com")).toBeNull();
  });

  it("keeps a plain wrong-password login on the form", async () => {
    mockLogin.mockRejectedValueOnce(
      new ApiError(401, "Invalid email or password"),
    );

    render(<LoginPage />);
    await fillAndSubmit();

    await waitFor(() => expect(mockLogin).toHaveBeenCalled());
    expect(mockRouterPush).not.toHaveBeenCalled();
  });

  it("lands on the group picker, not the marketing page", async () => {
    mockLogin.mockResolvedValueOnce(undefined);

    render(<LoginPage />);
    await fillAndSubmit();

    await waitFor(() => expect(mockRouterPush).toHaveBeenCalledWith("/t/new"));
  });
});
