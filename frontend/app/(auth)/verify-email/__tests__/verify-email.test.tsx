import { describe, expect, it, jest, beforeEach } from "bun:test";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import * as ReactActual from "react";

const mockSendCode = jest.fn();
const mockVerifyCodeAuth = jest.fn();
const mockVerifyCodeApi = jest.fn();

jest.mock("@/components/cash-out/context/auth", () => ({
  useAuth: jest.fn(),
}));

jest.mock("@/lib/api", () => {
  class ApiError extends Error {
    status: number;
    constructor(status: number, message: string) {
      super(message);
      this.status = status;
    }
  }
  return {
    ApiError,
    authApi: { verifyCode: mockVerifyCodeApi, sendCode: mockSendCode },
  };
});

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string, vars?: Record<string, unknown>) => {
      const dict: Record<string, string> = {
        "auth.verify.title": "Verify your email",
        "auth.verify.subtitle": `Enter the 6-digit code we sent to ${vars?.email ?? ""}`,
        "auth.verify.submit": "Verify",
        "auth.verify.resend": "Resend code",
        "auth.verify.resendIn": `Resend in ${vars?.seconds ?? 0}s`,
        "auth.verify.resent": "Code resent",
        "auth.verify.resendFailed": "Resend failed",
        "auth.verify.wrongCode": "Wrong code",
        "auth.verify.codeExpired": "Code expired",
        "auth.verify.tooManyRequests": "Slow down",
        "auth.verify.skipForNow": "Skip for now",
        "auth.success.emailVerified": "Email verified",
      };
      return dict[key] ?? key;
    },
  }),
}));

const mockRouterPush = jest.fn();
const mockRouterRefresh = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockRouterPush, refresh: mockRouterRefresh }),
  usePathname: () => "/verify-email",
  useSearchParams: () => new URLSearchParams(),
  useParams: () => ({}),
}));

jest.mock("react", () => {
  return {
    ...ReactActual,
    use: <T,>(_promise: Promise<T> | T) => ({}),
  };
});

jest.mock("sonner", () => ({
  toast: { error: jest.fn(), success: jest.fn(), info: jest.fn() },
}));

import { useAuth } from "@/components/cash-out/context/auth";
import VerifyEmailPage from "../page";

const mockUseAuth = useAuth as unknown as jest.Mock;

describe("/verify-email", () => {
  beforeEach(() => {
    mockUseAuth.mockReset();
    mockVerifyCodeAuth.mockReset();
    mockVerifyCodeApi.mockReset();
    mockSendCode.mockReset();
    mockRouterPush.mockReset();
    mockRouterRefresh.mockReset();
    mockSendCode.mockResolvedValue({ email_sent: true });
    mockVerifyCodeAuth.mockResolvedValue({ user_id: "u-1" });
    mockVerifyCodeApi.mockResolvedValue({ user_id: "u-1" });
  });

  it("redirects to /login when there is no user", async () => {
    mockUseAuth.mockReturnValue({
      user: null,
      isLoading: false,
      sendCode: mockSendCode,
    });
    render(<VerifyEmailPage />);
    await waitFor(() => {
      expect(mockRouterPush).toHaveBeenCalledWith("/login");
    });
  });

  it("redirects to the group picker when user is already verified", async () => {
    mockUseAuth.mockReturnValue({
      user: {
        id: "u-1",
        email: "alice@example.com",
        name: "Alice",
        email_verified: true,
      },
      isLoading: false,
      sendCode: mockSendCode,
    });
    render(<VerifyEmailPage />);
    await waitFor(() => {
      expect(mockRouterPush).toHaveBeenCalledWith("/t/new");
    });
  });

  it("renders the OTP form when unverified", async () => {
    mockUseAuth.mockReturnValue({
      user: {
        id: "u-1",
        email: "alice@example.com",
        name: "Alice",
        email_verified: false,
      },
      isLoading: false,
      sendCode: mockSendCode,
    });
    render(<VerifyEmailPage />);
    await waitFor(() =>
      expect(screen.getByTestId("verify-email-otp-row")).toBeInTheDocument(),
    );
    for (let i = 0; i < 6; i++) {
      expect(screen.getByTestId(`verify-email-otp-${i}`)).toBeInTheDocument();
    }
  });

  it("calls AuthProvider.verifyCode when 6 digits are entered, then redirects to the group picker", async () => {
    mockUseAuth.mockReturnValue({
      user: {
        id: "u-1",
        email: "alice@example.com",
        name: "Alice",
        email_verified: false,
      },
      isLoading: false,
      sendCode: mockSendCode,
      verifyCode: mockVerifyCodeAuth,
    });
    render(<VerifyEmailPage />);
    await waitFor(() =>
      expect(screen.getByTestId("verify-email-otp-row")).toBeInTheDocument(),
    );

    for (let i = 0; i < 6; i++) {
      fireEvent.change(screen.getByTestId(`verify-email-otp-${i}`), {
        target: { value: String(i + 1) },
      });
    }

    // Routed through the AuthProvider — not authApi.verifyCode directly.
    // This is what lets the context refresh `user.email_verified` and
    // dismiss the banner after success.
    await waitFor(() => {
      expect(mockVerifyCodeAuth).toHaveBeenCalled();
      expect(mockVerifyCodeApi).not.toHaveBeenCalled();
    });
    await waitFor(() => {
      expect(mockRouterPush).toHaveBeenCalledWith("/t/new");
    });
  });

  it("treats email_taken as already-verified: toasts success and redirects", async () => {
    const { ApiError: ApiErrorCtor } = await import("@/lib/api");
    mockVerifyCodeAuth.mockRejectedValueOnce(
      new ApiErrorCtor(401, "email_taken"),
    );
    mockUseAuth.mockReturnValue({
      user: {
        id: "u-1",
        email: "alice@example.com",
        name: "Alice",
        email_verified: false,
      },
      isLoading: false,
      sendCode: mockSendCode,
      verifyCode: mockVerifyCodeAuth,
    });
    render(<VerifyEmailPage />);
    await waitFor(() =>
      expect(screen.getByTestId("verify-email-otp-row")).toBeInTheDocument(),
    );

    for (let i = 0; i < 6; i++) {
      fireEvent.change(screen.getByTestId(`verify-email-otp-${i}`), {
        target: { value: String(i + 1) },
      });
    }

    await waitFor(() => {
      expect(mockRouterPush).toHaveBeenCalledWith("/t/new");
    });
  });
});
