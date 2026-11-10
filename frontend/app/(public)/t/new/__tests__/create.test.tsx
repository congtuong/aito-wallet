import { describe, expect, it, jest, beforeEach } from "bun:test";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

const mockTenantCreate = jest.fn();
const mockTenantList = jest.fn();
const mockTenantJoin = jest.fn();

class MockApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

jest.mock("@/lib/api", () => ({
  tenantApi: {
    create: mockTenantCreate,
    list: mockTenantList,
    join: mockTenantJoin,
  },
  ApiError: MockApiError,
}));

jest.mock("@/components/cash-out/context/auth", () => ({
  useAuth: () => ({ user: null }),
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        "home.createNewGroup": "Create new group",
        "home.createDesc": "Create a new badminton group",
        "home.groupNamePlaceholder": "Group name",
        "home.create": "Create",
        "home.pinLabel": "Group PIN",
        "home.pinPlaceholder": "6-digit PIN",
        "home.pinHelp": "Ask the admin for the PIN",
        "home.toast.groupCreated": "Group created!",
        "home.toast.groupJoined": "Joined!",
        "home.toast.createFailed": "Failed to create group",
        "settings.group.name": "Group name",
        "settings.pin.desc": "6-digit PIN required for new members",
        "settings.common.saving": "Creating…",
      };
      return dict[key] ?? key;
    },
    locale: "en",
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

jest.mock("sonner", () => ({
  toast: {
    error: jest.fn(),
    success: jest.fn(),
    info: jest.fn(),
  },
}));

import NewTenantPage from "../page";

const SHARE_LINK =
  "http://localhost:3000/t/tenant-7/share?share_token=3f2b9c1d";

describe("/t/new", () => {
  beforeEach(() => {
    mockTenantCreate.mockReset();
    mockTenantList.mockReset().mockResolvedValue([]);
    mockTenantJoin.mockReset();
    mockRouterPush.mockReset();
    mockRouterRefresh.mockReset();
  });

  it("lists the groups the user already belongs to", async () => {
    mockTenantList.mockResolvedValueOnce([
      { id: "tenant-1", name: "Saturday Club", has_pin: false, created_at: "2026-01-01T00:00:00" },
    ]);

    render(<NewTenantPage />);

    const link = await screen.findByRole("link", { name: /Saturday Club/ });
    expect(link).toHaveAttribute("href", "/t/tenant-1/dashboard");
  });

  it("joins a group from a pasted share link", async () => {
    mockTenantJoin.mockResolvedValueOnce({ id: "tenant-7" });

    render(<NewTenantPage />);
    fireEvent.change(screen.getByTestId("join-input"), {
      target: { value: SHARE_LINK },
    });
    fireEvent.click(screen.getByTestId("join-submit"));

    await waitFor(() => {
      expect(mockTenantJoin).toHaveBeenCalledWith({
        share_token: "3f2b9c1d",
        tenant_id: "tenant-7",
        pin: undefined,
      });
    });
    await waitFor(() => {
      expect(mockRouterPush).toHaveBeenCalledWith("/t/tenant-7/dashboard");
    });
  });

  it("joins by invite code when the input is not a link", async () => {
    mockTenantJoin.mockResolvedValueOnce({ id: "tenant-9" });

    render(<NewTenantPage />);
    fireEvent.change(screen.getByTestId("join-input"), {
      target: { value: " ab12cd " },
    });
    fireEvent.click(screen.getByTestId("join-submit"));

    await waitFor(() => {
      expect(mockTenantJoin).toHaveBeenCalledWith({
        invite_code: "AB12CD",
        pin: undefined,
      });
    });
  });

  it("asks for the PIN and resends the same request once the group demands one", async () => {
    mockTenantJoin
      .mockRejectedValueOnce(new MockApiError(400, "pin_required"))
      .mockResolvedValueOnce({ id: "tenant-7" });

    render(<NewTenantPage />);
    fireEvent.change(screen.getByTestId("join-input"), {
      target: { value: SHARE_LINK },
    });
    fireEvent.click(screen.getByTestId("join-submit"));

    const pinInput = await screen.findByTestId("join-pin");
    fireEvent.change(pinInput, { target: { value: "123456" } });
    fireEvent.click(screen.getByTestId("join-pin-submit"));

    await waitFor(() => {
      expect(mockTenantJoin).toHaveBeenLastCalledWith({
        share_token: "3f2b9c1d",
        tenant_id: "tenant-7",
        pin: "123456",
      });
    });
  });

  it("submits the create form and pushes to telegram-link", async () => {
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

  it("keeps the create button disabled until the group has a name", () => {
    render(<NewTenantPage />);
    expect(screen.getByTestId("new-group-submit")).toBeDisabled();
  });

  it("sends an unverified account to /verify-email instead of failing silently", async () => {
    mockTenantCreate.mockRejectedValueOnce(
      new MockApiError(403, "email_not_verified"),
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
