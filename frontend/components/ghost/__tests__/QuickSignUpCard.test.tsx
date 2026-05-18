import { describe, it, expect, jest, beforeEach } from "bun:test";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";

const mockRegister = jest.fn();
const mockPush = jest.fn();
const mockToastSuccess = jest.fn();
const mockToastError = jest.fn();

jest.mock("@/lib/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        "ghost.signup.title": "Create Your Account",
        "ghost.signup.subtitle":
          "Sign up to track balances across all groups and unlock full features.",
        "ghost.signup.cta": "Quick Sign Up",
        "ghost.signup.ctaDescription":
          "Create a full account to access all features",
        "ghost.signup.name": "Full Name",
        "ghost.signup.email": "Email",
        "ghost.signup.phone": "Phone Number",
        "ghost.signup.phoneHint":
          "Use the same phone number to auto-link your existing data",
        "ghost.signup.password": "Password",
        "ghost.signup.passwordHint": "At least 6 characters",
        "ghost.signup.submit": "Create Account",
        "ghost.signup.submitting": "Creating...",
        "ghost.signup.cancel": "Cancel",
        "ghost.signup.success": "Account created! Redirecting...",
        "ghost.signup.validation.required":
          "Please fill in name, email and password",
        "ghost.signup.validation.passwordMin":
          "Password must be at least 6 characters",
        "ghost.signup.error.emailTaken": "This email is already registered",
        "ghost.signup.error.failed":
          "Registration failed. Please try again.",
      };
      return dict[key] || key;
    },
    locale: "en",
  }),
}));

jest.mock("@/lib/auth", () => ({
  useAuth: () => ({
    register: mockRegister,
    user: null,
    isLoading: false,
  }),
}));

jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockPush, refresh: jest.fn() }),
}));

jest.mock("sonner", () => ({
  toast: { success: mockToastSuccess, error: mockToastError },
}));

jest.mock("gsap", () => {
  const tl = { fromTo: jest.fn(() => tl), to: jest.fn(() => tl) };
  const gsapMock = {
    fromTo: jest.fn(() => ({})),
    to: jest.fn(() => ({})),
    timeline: jest.fn(() => tl),
  };
  return { default: gsapMock, gsap: gsapMock };
});

import QuickSignUpCard from "../QuickSignUpCard";

const defaultProps = {
  memberName: "John Doe",
  memberPhone: "0912345678",
  memberUserId: null,
  tenantId: "tenant-1",
};

describe("QuickSignUpCard", () => {
  beforeEach(() => {
    mockRegister.mockReset();
    mockPush.mockReset();
    mockToastSuccess.mockReset();
    mockToastError.mockReset();
  });

  it("renders collapsed CTA button by default", () => {
    render(<QuickSignUpCard {...defaultProps} />);
    expect(screen.getByText("Quick Sign Up")).toBeInTheDocument();
    expect(screen.queryByText("Create Your Account")).not.toBeInTheDocument();
  });

  it("expands on CTA click and shows form fields", () => {
    render(<QuickSignUpCard {...defaultProps} />);
    fireEvent.click(screen.getByText("Quick Sign Up"));
    expect(screen.getByText("Create Your Account")).toBeInTheDocument();
    expect(screen.getByLabelText("Full Name")).toBeInTheDocument();
    expect(screen.getByLabelText("Email")).toBeInTheDocument();
    expect(screen.getByLabelText("Phone Number")).toBeInTheDocument();
    expect(screen.getByLabelText("Password")).toBeInTheDocument();
  });

  it("pre-fills name from memberName prop", () => {
    render(<QuickSignUpCard {...defaultProps} />);
    fireEvent.click(screen.getByText("Quick Sign Up"));
    expect(screen.getByLabelText("Full Name")).toHaveValue("John Doe");
  });

  it("pre-fills phone from memberPhone prop", () => {
    render(<QuickSignUpCard {...defaultProps} />);
    fireEvent.click(screen.getByText("Quick Sign Up"));
    expect(screen.getByLabelText("Phone Number")).toHaveValue("0912345678");
  });

  it("shows validation error when required fields are missing", () => {
    render(
      <QuickSignUpCard {...defaultProps} memberName="" memberPhone={null} />,
    );
    fireEvent.click(screen.getByText("Quick Sign Up"));
    fireEvent.click(screen.getByText("Create Account"));
    expect(mockToastError).toHaveBeenCalledWith(
      "Please fill in name, email and password",
    );
    expect(mockRegister).not.toHaveBeenCalled();
  });

  it("shows validation error when password is too short", () => {
    render(<QuickSignUpCard {...defaultProps} />);
    fireEvent.click(screen.getByText("Quick Sign Up"));

    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "test@test.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "12345" },
    });
    fireEvent.click(screen.getByText("Create Account"));

    expect(mockToastError).toHaveBeenCalledWith(
      "Password must be at least 6 characters",
    );
    expect(mockRegister).not.toHaveBeenCalled();
  });

  it("calls register with correct arguments on valid submit", async () => {
    mockRegister.mockResolvedValue(undefined);
    render(<QuickSignUpCard {...defaultProps} />);
    fireEvent.click(screen.getByText("Quick Sign Up"));

    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "test@test.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "secret123" },
    });
    fireEvent.click(screen.getByText("Create Account"));

    await waitFor(() => {
      expect(mockRegister).toHaveBeenCalledWith(
        "test@test.com",
        "secret123",
        "John Doe",
        "0912345678",
      );
    });
  });

  it("shows loading state during submission", async () => {
    let resolveRegister: () => void = () => {};
    mockRegister.mockReturnValue(
      new Promise<void>((resolve) => {
        resolveRegister = resolve;
      }),
    );

    render(<QuickSignUpCard {...defaultProps} />);
    fireEvent.click(screen.getByText("Quick Sign Up"));

    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "test@test.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "secret123" },
    });
    fireEvent.click(screen.getByText("Create Account"));

    expect(screen.getByText("Creating...")).toBeInTheDocument();
    expect(screen.getByLabelText("Email")).toBeDisabled();

    resolveRegister();
    await waitFor(() => {
      expect(screen.queryByText("Creating...")).not.toBeInTheDocument();
    });
  });

  it("redirects to tenant dashboard on success", async () => {
    mockRegister.mockResolvedValue(undefined);
    render(<QuickSignUpCard {...defaultProps} />);
    fireEvent.click(screen.getByText("Quick Sign Up"));

    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "test@test.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "secret123" },
    });
    fireEvent.click(screen.getByText("Create Account"));

    await waitFor(() => {
      expect(mockToastSuccess).toHaveBeenCalledWith(
        "Account created! Redirecting...",
      );
      expect(mockPush).toHaveBeenCalledWith("/t/tenant-1");
    });
  });

  it("shows error toast on registration failure", async () => {
    mockRegister.mockRejectedValue(new Error("Email already exists"));
    render(<QuickSignUpCard {...defaultProps} />);
    fireEvent.click(screen.getByText("Quick Sign Up"));

    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "taken@test.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "secret123" },
    });
    fireEvent.click(screen.getByText("Create Account"));

    await waitFor(() => {
      expect(mockToastError).toHaveBeenCalledWith("Email already exists");
    });
  });

  it("shows fallback error toast for non-Error thrown", async () => {
    mockRegister.mockRejectedValue("unknown error");
    render(<QuickSignUpCard {...defaultProps} />);
    fireEvent.click(screen.getByText("Quick Sign Up"));

    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "test@test.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "secret123" },
    });
    fireEvent.click(screen.getByText("Create Account"));

    await waitFor(() => {
      expect(mockToastError).toHaveBeenCalledWith(
        "Registration failed. Please try again.",
      );
    });
  });

  it("collapses form on cancel click", () => {
    render(<QuickSignUpCard {...defaultProps} />);
    fireEvent.click(screen.getByText("Quick Sign Up"));
    expect(screen.getByText("Create Your Account")).toBeInTheDocument();

    fireEvent.click(screen.getByText("Cancel"));
    expect(screen.queryByText("Create Your Account")).not.toBeInTheDocument();
    expect(screen.getByText("Quick Sign Up")).toBeInTheDocument();
  });

  it("returns null when memberUserId is set (already registered)", () => {
    const { container } = render(
      <QuickSignUpCard {...defaultProps} memberUserId="user-123" />,
    );
    expect(container.innerHTML).toBe("");
  });
});
