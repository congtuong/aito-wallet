import { describe, expect, it, jest, beforeEach } from "bun:test";
import { render, screen } from "@testing-library/react";

const mockCapture = jest.fn();
const mockGet = jest.fn();
const mockClear = jest.fn();
const mockRouterPush = jest.fn();

jest.mock("@/lib/helpers/share-token", () => ({
  captureShareTokenFromUrl: (...a: unknown[]) => mockCapture(...a),
  getShareToken: (...a: unknown[]) => mockGet(...a),
  clearShareToken: (...a: unknown[]) => mockClear(...a),
}));

jest.mock("@/components/cash-out/context/auth", () => ({
  useAuth: () => ({ user: null }),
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
        "share.openPin": "Sign in with PIN",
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

jest.mock("sonner", () => ({
  toast: { error: jest.fn() },
}));

jest.mock("@/components/layouts/PublicSplitLayout", () => ({
  PublicSplitLayout: ({ children }: { children: React.ReactNode }) => (
    <div data-testid="public-split-layout">{children}</div>
  ),
}));

import TenantSharePage from "../page";

describe("/share — landing page first-visit capture", () => {
  beforeEach(() => {
    mockCapture.mockReset();
    mockGet.mockReset();
    mockClear.mockReset();
    mockRouterPush.mockReset();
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
    expect(screen.getByTestId("public-split-layout")).toBeInTheDocument();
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
