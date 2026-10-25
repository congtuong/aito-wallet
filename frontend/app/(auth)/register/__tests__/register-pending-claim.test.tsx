import { describe, expect, it, jest, beforeEach } from "bun:test";
import { render, screen, waitFor } from "@testing-library/react";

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
        "auth.field.phoneNumber": "Phone Number",
        "auth.field.pin": "Group PIN",
        "auth.placeholder.fullName": "John Doe",
        "auth.placeholder.email": "you@example.com",
        "auth.placeholder.password": "password",
        "auth.placeholder.pin": "6-digit PIN",
        "auth.placeholder.phone": "0123456789",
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

jest.mock("sonner", () => ({
  toast: {
    error: jest.fn(),
    success: jest.fn(),
    info: jest.fn(),
  },
}));

import RegisterPage from "../page";
import { savePendingClaim } from "@/lib/context/storage";

describe("/register — pending claim prefill", () => {
  beforeEach(() => {
    mockSendCode.mockReset();
    mockVerifyCode.mockReset();
    mockRouterPush.mockReset();
    mockRouterRefresh.mockReset();
    localStorage.clear();
  });

  it("prefills the phone and name from the pending claim", async () => {
    // A member who signed in with a PIN lands here. The account must
    // carry the phone they signed in with — the backend links the ghost
    // row by it.
    savePendingClaim({
      phone: "0912345678",
      name: "Bob",
      tenantId: "tenant-1",
    });

    render(<RegisterPage />);

    await waitFor(() => {
      expect(
        (screen.getByTestId("register-phone") as HTMLInputElement).value,
      ).toBe("0912345678");
    });
    expect(
      (screen.getByTestId("register-name") as HTMLInputElement).value,
    ).toBe("Bob");
  });

  it("ignores a claim that belongs to another tenant", async () => {
    savePendingClaim({
      phone: "0912345678",
      name: "Bob",
      tenantId: "other-tenant",
    });

    render(<RegisterPage />);

    await waitFor(() => {
      expect(screen.getByTestId("register-phone")).toBeInTheDocument();
    });
    expect(
      (screen.getByTestId("register-phone") as HTMLInputElement).value,
    ).toBe("");
    expect(
      (screen.getByTestId("register-name") as HTMLInputElement).value,
    ).toBe("");
  });
});
