import { describe, expect, it, jest, beforeEach } from "bun:test";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

const mockVerifyCode = jest.fn();
const mockSendCode = jest.fn();

jest.mock("@/components/cash-out/context/auth", () => ({
  useAuth: () => ({
    user: null,
    isLoading: false,
    sendCode: mockSendCode,
    verifyCode: mockVerifyCode,
  }),
}));

jest.mock("@/lib/api", () => ({
  authApi: { resendCode: jest.fn() },
  ApiError: class ApiError extends Error {
    status: number;
    constructor(status: number, message: string) {
      super(message);
      this.status = status;
    }
  },
}));

const mockRouterPush = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockRouterPush, refresh: jest.fn() }),
  useSearchParams: () => new URLSearchParams("email=Verifier%40Example.com"),
  usePathname: () => "/verify-email",
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string, vars?: Record<string, unknown>) =>
      vars?.email ? `${key}:${vars.email}` : key,
    locale: "en",
  }),
}));

import VerifyEmailPage from "../page";
import {
  clearPendingVerification,
  savePendingVerification,
} from "@/lib/context/storage";

describe("verify-email for a logged-out, unverified account", () => {
  beforeEach(() => {
    mockVerifyCode.mockReset();
    mockSendCode.mockReset();
    mockRouterPush.mockReset();
    clearPendingVerification();
  });

  it("claims the code with the password carried from the login form", async () => {
    mockVerifyCode.mockResolvedValueOnce({});
    savePendingVerification({
      email: "verifier@example.com",
      password: "realpass123",
    });

    render(<VerifyEmailPage />);

    for (let i = 0; i < 6; i++) {
      fireEvent.change(screen.getByTestId(`verify-email-otp-${i}`), {
        target: { value: "1" },
      });
    }

    await waitFor(() => {
      expect(mockVerifyCode).toHaveBeenCalledWith({
        email: "verifier@example.com",
        code: "111111",
        password: "realpass123",
        confirm_password: "realpass123",
        name: "",
      });
    });
    await waitFor(() => expect(mockRouterPush).toHaveBeenCalledWith("/t/new"));
  });

  it("sends a logged-out visitor back to login when no handoff exists", async () => {
    render(<VerifyEmailPage />);

    await waitFor(() => expect(mockRouterPush).toHaveBeenCalledWith("/login"));
  });
});
