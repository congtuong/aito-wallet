import { describe, expect, it, jest, beforeEach } from "bun:test";
import { render, screen, waitFor } from "@testing-library/react";

const mockCapture = jest.fn();
const mockGet = jest.fn();
const mockClear = jest.fn();
const mockRouterPush = jest.fn();

jest.mock("@/lib/helpers/share-token", () => ({
  captureShareTokenFromUrl: (...a: unknown[]) => mockCapture(...a),
  getShareToken: (...a: unknown[]) => mockGet(...a),
  clearShareToken: (...a: unknown[]) => mockClear(...a),
}));

const mockJoin = jest.fn();
const mockList = jest.fn();
const mockUser: { current: unknown } = { current: null };

jest.mock("@/components/cash-out/context/auth", () => ({
  useAuth: () => ({ user: mockUser.current, hasCheckedSession: true }),
}));

jest.mock("@/components/settings/api/tenant", () => ({
  tenantApi: {
    join: (...a: unknown[]) => mockJoin(...a),
    list: (...a: unknown[]) => mockList(...a),
  },
}));

jest.mock("@/lib/api", () => ({
  ApiError: class ApiError extends Error {
    constructor(
      public status: number,
      message: string,
    ) {
      super(message);
    }
  },
  memberApi: {
    me: () =>
      Promise.resolve({
        id: "m-1",
        tenant_id: "tenant-42",
        user_id: "user-1",
        name: "Admin",
        role: "owner",
      }),
  },
}));

jest.mock("@/lib/hooks/use-current-tenant", () => ({
  useCurrentTenant: () => ({ storedTenantId: null }),
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        "share.badmintonManagement": "Badminton Management",
        "share.title": "CourtPay",
        "share.subtitle": "Track courts and balances.",
        "share.legal": "By joining, you accept the group's records.",
        "share.eyebrow": "Invitation",
        "share.heading": "Join this group",
        "share.body": "One tap to join.",
        "share.cta": "Join this group",
        "share.ctaOpen": "Open dashboard",
        "share.or": "or",
        "share.openPin": "Sign in with PIN",
        "share.openLogin": "Already have an account? Sign in",
        "share.joined": "You are in the group",
        "share.joinFailed": "We could not add you to the group. Try again.",
        "share.savedOnDevice": "Saved on this device.",
        "share.tenantFallback": "Badminton Group",
        "share.missingLink": "This invitation link is missing",
        "share.missingLinkDesc":
          "Ask the person who sent it to re-share the link.",
        "share.missingLinkCta": "Back to home",
      };
      return dict[key] ?? key;
    },
  }),
}));

jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockRouterPush }),
  useSearchParams: () =>
    new URLSearchParams("share_token=URL-TOKEN&name=Test+Club"),
  useParams: () => ({ tenantId: "tenant-42" }),
}));

jest.mock("next/link", () => ({
  __esModule: true,
  default: ({ children, href, ...rest }: React.ComponentProps<"a">) => (
    <a href={String(href)} {...rest}>
      {children}
    </a>
  ),
}));

jest.mock("sonner", () => ({
  toast: { error: jest.fn() },
}));

import TenantSharePage from "../page";

describe("/share — landing page first-visit capture", () => {
  beforeEach(() => {
    mockCapture.mockReset();
    mockGet.mockReset();
    mockClear.mockReset();
    mockRouterPush.mockReset();
    mockJoin.mockReset();
    mockList.mockReset();
    mockList.mockResolvedValue([]);
    mockUser.current = null;
  });

  it("calls captureShareTokenFromUrl before consulting localStorage", () => {
    // URL mock returns ?share_token=URL-TOKEN, so capture returns it.
    mockCapture.mockReturnValueOnce("URL-TOKEN");
    mockGet.mockReturnValueOnce(null);

    render(<TenantSharePage />);

    // The URL token is handed to the helper so the page works for a
    // visitor with no localStorage mirror yet.
    expect(mockCapture).toHaveBeenCalledWith("tenant-42", "URL-TOKEN");
    // The landing card renders (not the missing-link EmptyState).
    expect(
      screen.queryByText("This invitation link is missing"),
    ).not.toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Test Club" }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("join-cta")).toBeInTheDocument();
  });

  it("accepts ?share_token= from the URL when localStorage is empty", () => {
    // The unified link the admin copies is
    // `…/t/{tenantId}/share?share_token=…`. A recipient opening it for
    // the first time has no stored token — the URL must be enough.
    mockCapture.mockReturnValueOnce("URL-TOKEN");
    mockGet.mockReturnValueOnce(null);

    render(<TenantSharePage />);

    expect(
      screen.queryByText("This invitation link is missing"),
    ).not.toBeInTheDocument();
    expect(screen.getByTestId("join-cta")).toBeInTheDocument();
    expect(screen.getByTestId("open-pin-cta")).toBeInTheDocument();
  });

  it("offers a way in for someone who already has an account", () => {
    // The PIN path needs a PIN they may not have, and registering again
    // is not an option — so the landing needs the ordinary sign-in.
    mockCapture.mockReturnValueOnce("URL-TOKEN");
    mockGet.mockReturnValueOnce(null);

    render(<TenantSharePage />);

    expect(screen.getByTestId("open-login-cta")).toBeInTheDocument();
  });

  it("sends a staff member straight to the dashboard", async () => {
    // Staff keep the management shell; members/ghosts use the portal.
    mockCapture.mockReturnValueOnce("URL-TOKEN");
    mockGet.mockReturnValueOnce(null);
    mockUser.current = { id: "user-1" };
    mockList.mockResolvedValueOnce([{ id: "tenant-42" }]);

    const { fireEvent } = await import("@testing-library/react");
    render(<TenantSharePage />);

    // The membership is fetched, so the CTA settles on the dashboard.
    await waitFor(() => {
      expect(screen.getByTestId("open-dashboard-cta")).toBeInTheDocument();
    });
    fireEvent.click(screen.getByTestId("open-dashboard-cta"));
    expect(mockRouterPush).toHaveBeenCalledWith("/t/tenant-42/dashboard");
    expect(mockJoin).not.toHaveBeenCalled();
  });

  it("joins the group when the visitor already has an account", async () => {
    mockCapture.mockReturnValueOnce("URL-TOKEN");
    mockGet.mockReturnValueOnce(null);
    mockUser.current = { id: "user-1" };
    mockJoin.mockResolvedValueOnce({ id: "tenant-42" });

    const { fireEvent } = await import("@testing-library/react");
    render(<TenantSharePage />);

    fireEvent.click(screen.getByTestId("join-cta"));

    expect(mockJoin).toHaveBeenCalledWith({
      share_token: "URL-TOKEN",
      tenant_id: "tenant-42",
      pin: undefined,
    });
    mockUser.current = null;
  });

  it("shows missing-link EmptyState when neither URL nor storage has a token", () => {
    mockCapture.mockReturnValueOnce(null);
    mockGet.mockReturnValueOnce(null);

    render(<TenantSharePage />);

    expect(
      screen.getByText("This invitation link is missing"),
    ).toBeInTheDocument();
    expect(screen.queryByTestId("join-cta")).not.toBeInTheDocument();
    expect(screen.queryByTestId("open-pin-cta")).not.toBeInTheDocument();
  });
});
