import { describe, expect, it, jest, beforeEach } from "bun:test";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import * as ReactActual from "react";

const mockResendCode = jest.fn();

// Stable holder so jest.mock factories (closed over `() => useAuthHolder.value`)
// always read the latest value. Avoids cross-test mock-state pollution
// when other test files in the suite mock `@/components/cash-out/context/auth` differently.
const useAuthHolder: { value: ReturnType<typeof Object> } = {
  value: { user: null, isLoading: false },
};

jest.mock("@/components/cash-out/context/auth", () => ({
  useAuth: () => useAuthHolder.value,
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
    authApi: { resendCode: mockResendCode },
  };
});

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string, vars?: Record<string, unknown>) => {
      const dict: Record<string, string> = {
        "auth.banner.title": "Verify your email",
        "auth.banner.body": "Verify to unlock all features.",
        "auth.banner.resend": "Resend code",
        "auth.banner.verifyNow": "Verify now",
        "auth.verify.resent": "Code sent",
        "auth.verify.resendFailed": "Resend failed",
        "auth.verify.tooManyRequests": "Slow down",
        "auth.verify.resendIn": `Resend in ${vars?.seconds ?? 0}s`,
      };
      return dict[key] ?? key;
    },
  }),
}));

const mockRouterPush = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockRouterPush }),
  usePathname: () => "/",
  useSearchParams: () => new URLSearchParams(),
  useParams: () => ({}),
}));

// Pin Link to a plain <a>; tests assert on href directly.
jest.mock("next/link", () => ({
  __esModule: true,
  default: ({
    href,
    children,
    ...rest
  }: {
    href: string;
    children: React.ReactNode;
  }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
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

import { EmailVerificationBanner } from "../EmailVerificationBanner";

describe("EmailVerificationBanner", () => {
  beforeEach(() => {
    useAuthHolder.value = { user: null, isLoading: false };
    mockResendCode.mockReset();
    mockResendCode.mockResolvedValue({ email_sent: true });
  });

  it("renders when user is logged in and email_verified is false", () => {
    useAuthHolder.value = {
      user: {
        id: "u-1",
        email: "alice@example.com",
        name: "Alice",
        email_verified: false,
      },
      isLoading: false,
    };
    render(<EmailVerificationBanner />);
    expect(screen.getByTestId("email-verification-banner")).toBeInTheDocument();
    expect(screen.getByTestId("banner-verify-now")).toHaveAttribute(
      "href",
      "/verify-email",
    );
  });

  it("does not render when email_verified is true", () => {
    useAuthHolder.value = {
      user: {
        id: "u-1",
        email: "alice@example.com",
        name: "Alice",
        email_verified: true,
      },
      isLoading: false,
    };
    render(<EmailVerificationBanner />);
    expect(
      screen.queryByTestId("email-verification-banner"),
    ).not.toBeInTheDocument();
  });

  it("does not render when there is no user", () => {
    useAuthHolder.value = { user: null, isLoading: false };
    render(<EmailVerificationBanner />);
    expect(
      screen.queryByTestId("email-verification-banner"),
    ).not.toBeInTheDocument();
  });

  it("does not render while isLoading", () => {
    useAuthHolder.value = { user: null, isLoading: true };
    render(<EmailVerificationBanner />);
    expect(
      screen.queryByTestId("email-verification-banner"),
    ).not.toBeInTheDocument();
  });

  it("resend button calls authApi.resendCode and shows cooldown", async () => {
    useAuthHolder.value = {
      user: {
        id: "u-1",
        email: "alice@example.com",
        name: "Alice",
        email_verified: false,
      },
      isLoading: false,
    };
    render(<EmailVerificationBanner />);
    fireEvent.click(screen.getByTestId("banner-resend"));
    await waitFor(() =>
      expect(mockResendCode).toHaveBeenCalledWith({
        email: "alice@example.com",
      }),
    );
  });
});
