import { describe, expect, it, jest, beforeEach } from "bun:test";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import * as ReactActual from "react";

const mockSendCode = jest.fn();
const mockVerifyCode = jest.fn();

jest.mock("@/components/cash-out/context/auth", () => ({
  useAuth: () => ({
    user: null,
    sendCode: mockSendCode,
    verifyCode: mockVerifyCode,
  }),
}));

jest.mock("@/lib/api", () => ({
  // The register page sends the token the PIN sign-in minted, so the
  // backend can hand the member's own row over to the new account.
  getAccessToken: () => null,
  ApiError: class ApiError extends Error {
    status: number;
    constructor(status: number, message: string) {
      super(message);
      this.status = status;
    }
  },
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string, vars?: Record<string, unknown>) => {
      const dict: Record<string, string> = {
        "auth.title.register": "Register",
        "auth.register.subtitle": "Create your account",
        "auth.field.fullName": "Full Name",
        "auth.field.email": "Email",
        "auth.field.password": "Password",
        "auth.field.pin": "Group PIN",
        "auth.placeholder.fullName": "John Doe",
        "auth.placeholder.email": "you@example.com",
        "auth.placeholder.password": "password",
        "auth.placeholder.pin": "6-digit PIN",
        "auth.action.registering": "Registering...",
        "auth.action.register": "Register",
        "auth.validation.requiredFields": "All fields required",
        "auth.validation.passwordMin": "Password must be 6+ chars",
        "auth.success.register": "Registered!",
        "auth.error.registerFailed": "Registration failed",
        "auth.error.pinRequired": "PIN required",
        "auth.error.invalidShareToken": "Invalid share token",
        "auth.link.haveAccount": "Have an account?",
        "auth.link.login": "Login",
        "auth.verify.title": "Verify your email",
        "auth.verify.subtitle": `Enter the 6-digit code sent to ${vars?.email ?? ""}`,
        "auth.verify.submit": "Verify",
        "auth.verify.resend": "Resend code",
        "auth.verify.resendIn": `Resend in ${vars?.seconds ?? 0}s`,
        "auth.verify.resent": "Code resent",
        "auth.verify.resendFailed": "Resend failed",
        "auth.verify.editEmail": "Use a different email",
        "auth.verify.wrongCode": "Wrong code",
        "auth.verify.codeExpired": "Code expired",
        "auth.verify.tooManyRequests": "Too many requests, try again later",
      };
      return dict[key] ?? key;
    },
  }),
}));

const mockRouterPush = jest.fn();
const mockRouterRefresh = jest.fn();

jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockRouterPush, refresh: mockRouterRefresh }),
  usePathname: () => "/register",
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
  toast: {
    error: jest.fn(),
    success: jest.fn(),
    info: jest.fn(),
  },
}));

import RegisterPage from "../page";

function fillStep1(
  name = "Alice",
  email = "alice@example.com",
  pwd = "goodpass123",
) {
  fireEvent.change(screen.getByTestId("register-name"), {
    target: { value: name },
  });
  fireEvent.change(screen.getByTestId("register-email"), {
    target: { value: email },
  });
  fireEvent.change(screen.getByTestId("register-password"), {
    target: { value: pwd },
  });
  fireEvent.change(screen.getByTestId("register-confirm-password"), {
    target: { value: pwd },
  });
}

describe("/register — 2-step wizard (no share context)", () => {
  beforeEach(() => {
    mockSendCode.mockReset();
    mockVerifyCode.mockReset();
    mockRouterPush.mockReset();
    mockRouterRefresh.mockReset();
    mockSendCode.mockResolvedValue({ email_sent: true });
  });

  it("renders step1 name/email/password/confirm fields", () => {
    render(<RegisterPage />);
    expect(screen.getByTestId("register-name")).toBeInTheDocument();
    expect(screen.getByTestId("register-email")).toBeInTheDocument();
    expect(screen.getByTestId("register-password")).toBeInTheDocument();
    expect(screen.getByTestId("register-confirm-password")).toBeInTheDocument();
    expect(screen.getByTestId("register-submit")).toBeInTheDocument();
  });

  it("rejects step1 when password and confirm_password do not match", async () => {
    const { toast } = await import("sonner");
    render(<RegisterPage />);
    fillStep1("Alice", "alice@example.com", "goodpass123");
    fireEvent.change(screen.getByTestId("register-confirm-password"), {
      target: { value: "different999" },
    });
    fireEvent.click(screen.getByTestId("register-submit"));
    await waitFor(() => {
      expect(toast.error).toHaveBeenCalled();
      expect(mockSendCode).not.toHaveBeenCalled();
    });
  });

  it("step1 calls sendCode on submit and advances to step2", async () => {
    render(<RegisterPage />);
    fillStep1();
    fireEvent.click(screen.getByTestId("register-submit"));

    await waitFor(() => {
      expect(mockSendCode).toHaveBeenCalledWith({
        email: "alice@example.com",
        name: "Alice",
      });
    });
    await waitFor(() => {
      expect(screen.getByTestId("register-otp")).toBeInTheDocument();
    });
  });

  it("step2 renders 6 single-digit inputs", async () => {
    render(<RegisterPage />);
    fillStep1();
    fireEvent.click(screen.getByTestId("register-submit"));
    await waitFor(() =>
      expect(screen.getByTestId("register-otp")).toBeInTheDocument(),
    );
    for (let i = 0; i < 6; i++) {
      expect(screen.getByTestId(`register-otp-${i}`)).toBeInTheDocument();
    }
  });

  it("step2 calls verifyCode once 6 digits are entered and routes to /t/new", async () => {
    mockVerifyCode.mockResolvedValueOnce({
      access_token: "x",
      refresh_token: "y",
      user_id: "u-1",
      name: "Alice",
      email: "alice@example.com",
    });

    render(<RegisterPage />);
    fillStep1();
    fireEvent.click(screen.getByTestId("register-submit"));
    await waitFor(() =>
      expect(screen.getByTestId("register-otp")).toBeInTheDocument(),
    );

    for (let i = 0; i < 6; i++) {
      fireEvent.change(screen.getByTestId(`register-otp-${i}`), {
        target: { value: String(i + 1) },
      });
    }

    await waitFor(() => {
      expect(mockVerifyCode).toHaveBeenCalledWith({
        email: "alice@example.com",
        code: "123456",
        password: "goodpass123",
        confirm_password: "goodpass123",
        name: "Alice",
        share_token: undefined,
        tenant_id: undefined,
        pin: undefined,
      });
    });
    await waitFor(() => {
      expect(mockRouterPush).toHaveBeenCalledWith("/t/new");
    });
  });

  it("step2 wrong code clears inputs and focuses first box", async () => {
    const { ApiError } = await import("@/lib/api");
    mockVerifyCode.mockRejectedValueOnce(
      new (ApiError as unknown as new (s: number, m: string) => Error)(
        401,
        "code_invalid",
      ),
    );

    render(<RegisterPage />);
    fillStep1();
    fireEvent.click(screen.getByTestId("register-submit"));
    await waitFor(() =>
      expect(screen.getByTestId("register-otp")).toBeInTheDocument(),
    );

    for (let i = 0; i < 6; i++) {
      fireEvent.change(screen.getByTestId(`register-otp-${i}`), {
        target: { value: "9" },
      });
    }

    await waitFor(() => {
      expect(screen.getByTestId("register-otp-0")).toHaveValue("");
    });
  });
});
