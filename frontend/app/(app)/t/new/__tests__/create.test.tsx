import { describe, expect, it, jest, beforeEach } from "bun:test";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import * as ReactActual from "react";

const mockTenantCreate = jest.fn();

jest.mock("@/lib/api", () => ({
  tenantApi: {
    create: mockTenantCreate,
  },
  ApiError: class ApiError extends Error {
    status: number;
    detail?: string;
    constructor(status: number, message: string, detail?: string) {
      super(message);
      this.status = status;
      this.detail = detail;
    }
  },
}));

jest.mock("@/components/cash-out/context/auth", () => ({
  useAuth: () => ({ user: null }),
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        "home.title": "CourtPay",
        "home.createNewGroup": "Create new group",
        "home.createDesc": "Create a new badminton group",
        "home.groupNamePlaceholder": "Group name",
        "home.create": "Create",
        "home.pinLabel": "Group PIN",
        "home.pinPlaceholder": "6-digit PIN",
        "home.toast.groupCreated": "Group created!",
        "home.toast.createFailed": "Failed to create group",
        "auth.error.emailNotVerified": "Verify your email",
        "settings.group.name": "Group name",
        "settings.pin.desc": "6-digit PIN required for new members",
        "settings.common.saving": "Creating…",
      };
      return dict[key] ?? key;
    },
  }),
}));

const mockRouterPush = jest.fn();
const mockRouterRefresh = jest.fn();

jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockRouterPush, refresh: mockRouterRefresh }),
  usePathname: () => "/t/new",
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

import NewTenantPage from "../page";

describe("/t/new", () => {
  beforeEach(() => {
    mockTenantCreate.mockReset();
    mockRouterPush.mockReset();
    mockRouterRefresh.mockReset();
  });

  it("submits and pushes to /t/<id>/telegram-link on success", async () => {
    mockTenantCreate.mockResolvedValueOnce({ id: "tenant-42" });

    render(<NewTenantPage />);
    fireEvent.change(screen.getByTestId("new-group-name"), {
      target: { value: "Saturday Club" },
    });
    fireEvent.click(screen.getByTestId("new-group-submit"));

    await waitFor(() => {
      expect(mockTenantCreate).toHaveBeenCalledWith({
        name: "Saturday Club",
        pin: undefined,
      });
    });
    await waitFor(() => {
      expect(mockRouterPush).toHaveBeenCalledWith("/t/tenant-42/telegram-link");
    });
  });

  it("submit button disabled when name is empty", () => {
    render(<NewTenantPage />);
    expect(screen.getByTestId("new-group-submit")).toBeDisabled();
  });

  it("accepts a 6-digit PIN", async () => {
    mockTenantCreate.mockResolvedValueOnce({ id: "tenant-99" });

    render(<NewTenantPage />);
    fireEvent.change(screen.getByTestId("new-group-name"), {
      target: { value: "PIN Club" },
    });
    fireEvent.change(screen.getByTestId("new-group-pin"), {
      target: { value: "123456" },
    });
    fireEvent.click(screen.getByTestId("new-group-submit"));

    await waitFor(() => {
      expect(mockTenantCreate).toHaveBeenCalledWith({
        name: "PIN Club",
        pin: "123456",
      });
    });
  });

  it("redirects to /verify-email when backend rejects with 403 email_not_verified", async () => {
    const { ApiError } = await import("@/lib/api");
    mockTenantCreate.mockRejectedValueOnce(
      new (ApiError as unknown as new (s: number, m: string) => Error)(
        403,
        "email_not_verified",
      ),
    );

    render(<NewTenantPage />);
    fireEvent.change(screen.getByTestId("new-group-name"), {
      target: { value: "Unverified Club" },
    });
    fireEvent.click(screen.getByTestId("new-group-submit"));

    await waitFor(() => {
      expect(mockRouterPush).toHaveBeenCalledWith("/verify-email");
    });
  });
});
