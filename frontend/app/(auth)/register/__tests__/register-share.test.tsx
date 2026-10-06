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

describe("/register — share context (share_token + tenant_id)", () => {
  beforeEach(() => {
    mockRegister.mockReset();
    mockRouterPush.mockReset();
    mockRouterRefresh.mockReset();
  });

  it("passes share_token + tenant_id to register and pushes to /t/<id>/telegram-link on success", async () => {
    mockRegister.mockResolvedValueOnce({
      access_token: "x",
      refresh_token: "y",
      user_id: "u-1",
      name: "Bob",
      email: "bob@example.com",
      tenant_id: "tenant-1",
      member_id: "m-1",
    });

    render(<RegisterPage />);
    fireEvent.change(screen.getByTestId("register-name"), {
      target: { value: "Bob" },
    });
    fireEvent.change(screen.getByTestId("register-email"), {
      target: { value: "bob@example.com" },
    });
    fireEvent.change(screen.getByTestId("register-password"), {
      target: { value: "goodpass123" },
    });
    fireEvent.click(screen.getByTestId("register-submit"));

    await waitFor(() => {
      expect(mockRegister).toHaveBeenCalledWith(
        "bob@example.com",
        "goodpass123",
        "Bob",
        undefined,
        {
          share_token: "TOKEN",
          tenant_id: "tenant-1",
          pin: undefined,
        },
      );
    });
    await waitFor(() => {
      expect(mockRouterPush).toHaveBeenCalledWith("/t/tenant-1/telegram-link");
    });
  });

  it("reveals the PIN field when backend returns 400 pin_required", async () => {
    const { ApiError } = await import("@/lib/api");
    mockRegister.mockRejectedValueOnce(new ApiError(400, "pin_required"));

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
    fireEvent.click(screen.getByTestId("register-submit"));

    await waitFor(() => {
      expect(screen.getByTestId("register-pin")).toBeInTheDocument();
    });
    // No navigation — stay on page to collect PIN.
    expect(mockRouterPush).not.toHaveBeenCalled();
  });

  it("falls back to /t/new when share context present but join did not happen", async () => {
    mockRegister.mockResolvedValueOnce({
      access_token: "x",
      refresh_token: "y",
      user_id: "u-1",
      name: "Dave",
      email: "dave@example.com",
      tenant_id: null,
      member_id: null,
    });

    render(<RegisterPage />);
    fireEvent.change(screen.getByTestId("register-name"), {
      target: { value: "Dave" },
    });
    fireEvent.change(screen.getByTestId("register-email"), {
      target: { value: "dave@example.com" },
    });
    fireEvent.change(screen.getByTestId("register-password"), {
      target: { value: "goodpass123" },
    });
    fireEvent.click(screen.getByTestId("register-submit"));

    await waitFor(() => {
      expect(mockRouterPush).toHaveBeenCalledWith("/t/new");
    });
  });
});
