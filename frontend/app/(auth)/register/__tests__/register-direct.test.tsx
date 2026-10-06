import { describe, expect, it, jest, beforeEach } from "bun:test";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import * as ReactActual from "react";

const mockRegister = jest.fn();

jest.mock("@/lib/auth", () => ({
  useAuth: () => ({
    user: null,
    register: mockRegister,
  }),
}));

jest.mock("@/lib/api", () => ({
  ApiError: class ApiError extends Error {
    status: number;
    constructor(status: number, message: string) {
      super(message);
      this.status = status;
    }
  },
}));

jest.mock("@/lib/locale-context", () => ({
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
        "auth.error.pinRequired": "PIN required",
        "auth.error.invalidShareToken": "Invalid share token",
        "auth.link.haveAccount": "Have an account?",
        "auth.link.login": "Login",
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
  // No share context — direct signup path.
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

describe("/register — direct signup (no share context)", () => {
  beforeEach(() => {
    mockRegister.mockReset();
    mockRouterPush.mockReset();
    mockRouterRefresh.mockReset();
  });

  it("renders name/email/password fields", () => {
    render(<RegisterPage />);
    expect(screen.getByTestId("register-name")).toBeInTheDocument();
    expect(screen.getByTestId("register-email")).toBeInTheDocument();
    expect(screen.getByTestId("register-password")).toBeInTheDocument();
    expect(screen.getByTestId("register-submit")).toBeInTheDocument();
  });

  it("submits without share context and pushes to /t/new", async () => {
    mockRegister.mockResolvedValueOnce({
      access_token: "x",
      refresh_token: "y",
      user_id: "u-1",
      name: "Alice",
      email: "alice@example.com",
    });

    render(<RegisterPage />);
    fireEvent.change(screen.getByTestId("register-name"), {
      target: { value: "Alice" },
    });
    fireEvent.change(screen.getByTestId("register-email"), {
      target: { value: "alice@example.com" },
    });
    fireEvent.change(screen.getByTestId("register-password"), {
      target: { value: "goodpass123" },
    });
    fireEvent.click(screen.getByTestId("register-submit"));

    await waitFor(() => {
      expect(mockRegister).toHaveBeenCalledWith(
        "alice@example.com",
        "goodpass123",
        "Alice",
        undefined,
        {
          share_token: undefined,
          tenant_id: undefined,
          pin: undefined,
        },
      );
    });
    await waitFor(() => {
      expect(mockRouterPush).toHaveBeenCalledWith("/t/new");
    });
  });
});