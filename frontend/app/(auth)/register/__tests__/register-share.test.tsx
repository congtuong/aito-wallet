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
    t: (key: string) => {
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
        "auth.error.emailTaken": "That email already has an account.",
        "auth.error.emailDispatchFailed": "Could not send the email. Try again.",
        "auth.error.signInInstead": "Sign in instead",
        "auth.error.pinRequired": "PIN required",
        "auth.error.invalidShareToken": "Invalid share token",
        "auth.link.haveAccount": "Have an account?",
        "auth.link.login": "Login",
        "auth.verify.submit": "Verify",
        "auth.verify.resend": "Resend code",
        "auth.verify.editEmail": "Use a different email",
        "auth.verify.wrongCode": "Wrong code",
        "auth.verify.codeExpired": "Code expired",
        "auth.verify.tooManyRequests": "Too many requests",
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
  useSearchParams: () =>
    new URLSearchParams("share_token=TOKEN&tenant_id=tenant-1"),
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

async function fillStep1AndAdvance(
  name = "Bob",
  email = "bob@example.com",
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
  fireEvent.click(screen.getByTestId("register-submit"));
  await waitFor(() =>
    expect(screen.getByTestId("register-otp")).toBeInTheDocument(),
  );
  for (let i = 0; i < 6; i++) {
    fireEvent.change(screen.getByTestId(`register-otp-${i}`), {
      target: { value: "1" },
    });
  }
}

async function fillStep1(
  name = "Bob",
  email = "bob@example.com",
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
  fireEvent.click(screen.getByTestId("register-submit"));
}

describe("/register — existing account and undeliverable codes", () => {
  beforeEach(() => {
    mockSendCode.mockReset();
    mockVerifyCode.mockReset();
    mockRouterPush.mockReset();
    mockRouterRefresh.mockReset();
  });

  it("does not advance to the code step when the email already has an account", async () => {
    // The backend answers 409 email_taken instead of pretending it sent a
    // code; the form must say so and leave the person on step 1.
    const { ApiError } = await import("@/lib/api");
    mockSendCode.mockRejectedValueOnce(new ApiError(409, "email_taken"));

    render(<RegisterPage />);
    await fillStep1();

    await waitFor(() => {
      expect(screen.getByTestId("register-email-taken")).toHaveTextContent(
        "That email already has an account.",
      );
    });
    expect(screen.queryByTestId("register-otp")).toBeNull();
  });

  it("reports a broker failure instead of waiting for a code", async () => {
    const { ApiError } = await import("@/lib/api");
    mockSendCode.mockRejectedValueOnce(
      new ApiError(503, "email_dispatch_failed"),
    );

    render(<RegisterPage />);
    await fillStep1();

    await waitFor(() => {
      expect(screen.queryByTestId("register-otp")).toBeNull();
    });
    expect(screen.getByTestId("register-submit")).toBeInTheDocument();
  });

  it("treats email_sent=false as a failed dispatch", async () => {
    mockSendCode.mockResolvedValueOnce({ email_sent: false });

    render(<RegisterPage />);
    await fillStep1();

    await waitFor(() => {
      expect(screen.queryByTestId("register-otp")).toBeNull();
    });
  });
});

describe("/register — share context (share_token + tenant_id)", () => {
  beforeEach(() => {
    mockSendCode.mockReset();
    mockVerifyCode.mockReset();
    mockRouterPush.mockReset();
    mockRouterRefresh.mockReset();
    mockSendCode.mockResolvedValue({ email_sent: true });
  });

  it("passes share_token + tenant_id to verifyCode and pushes to /t/<id>/telegram-link on success", async () => {
    mockVerifyCode.mockResolvedValueOnce({
      access_token: "x",
      refresh_token: "y",
      user_id: "u-1",
      name: "Bob",
      email: "bob@example.com",
      tenant_id: "tenant-1",
      member_id: "m-1",
    });

    render(<RegisterPage />);
    await fillStep1AndAdvance();

    await waitFor(() => {
      expect(mockVerifyCode).toHaveBeenCalledWith({
        email: "bob@example.com",
        code: "111111",
        password: "goodpass123",
        confirm_password: "goodpass123",
        name: "Bob",
        share_token: "TOKEN",
        tenant_id: "tenant-1",
        pin: undefined,
      });
    });
    await waitFor(() => {
      expect(mockRouterPush).toHaveBeenCalledWith("/t/tenant-1/telegram-link");
    });
  });

  it("offers the sign-in when the email already has an account", async () => {
    // Registering an existing email cannot succeed — the account is
    // already there. Saying so with a way in beats a raw error code.
    const { ApiError } = await import("@/lib/api");
    mockVerifyCode.mockRejectedValueOnce(new ApiError(401, "email_taken"));

    render(<RegisterPage />);
    await fillStep1AndAdvance();

    await waitFor(() => {
      expect(screen.getByTestId("register-email-taken")).toHaveTextContent(
        "That email already has an account.",
      );
    });
    expect(screen.getByTestId("register-email-taken-login")).toHaveTextContent(
      "Sign in instead",
    );
  });

  it("does not ask for a group PIN before the backend requires one", () => {
    render(<RegisterPage />);
    expect(screen.queryByTestId("register-pin")).toBeNull();
  });

  it("reveals the PIN field when verifyCode returns 400 pin_required", async () => {
    const { ApiError } = await import("@/lib/api");
    mockVerifyCode.mockRejectedValueOnce(new ApiError(400, "pin_required"));

    render(<RegisterPage />);
    fireEvent.change(screen.getByTestId("register-name"), {
      target: { value: "Carol" },
    });
    fireEvent.change(screen.getByTestId("register-email"), {
      target: { value: "carol@example.com" },
    });
    fireEvent.change(screen.getByTestId("register-password"), {
      target: { value: "goodpass123" },
    });
    fireEvent.change(screen.getByTestId("register-confirm-password"), {
      target: { value: "goodpass123" },
    });
    fireEvent.click(screen.getByTestId("register-submit"));
    await waitFor(() =>
      expect(screen.getByTestId("register-otp")).toBeInTheDocument(),
    );
    for (let i = 0; i < 6; i++) {
      fireEvent.change(screen.getByTestId(`register-otp-${i}`), {
        target: { value: "1" },
      });
    }

    await waitFor(() => {
      expect(screen.getByTestId("register-pin")).toBeInTheDocument();
    });
    expect(mockRouterPush).not.toHaveBeenCalled();
  });

  it("falls back to /t/new when share context present but join did not happen", async () => {
    mockVerifyCode.mockResolvedValueOnce({
      access_token: "x",
      refresh_token: "y",
      user_id: "u-1",
      name: "Dave",
      email: "dave@example.com",
      tenant_id: null,
      member_id: null,
    });

    render(<RegisterPage />);
    await fillStep1AndAdvance("Dave", "dave@example.com");

    await waitFor(() => {
      expect(mockRouterPush).toHaveBeenCalledWith("/t/new");
    });
  });
});
