import { describe, expect, it, jest, beforeEach } from "bun:test";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

const mockGhostLogin = jest.fn();
const mockSetTokens = jest.fn();
const mockToastSuccess = jest.fn();
const mockToastError = jest.fn();

jest.mock("@/lib/api", () => {
  class ApiError extends Error {
    status: number;
    constructor(status: number, message: string) {
      super(message);
      this.status = status;
    }
  }
  return {
    ApiError,
    authApi: { ghostLogin: mockGhostLogin },
    setTokens: mockSetTokens,
  };
});

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        "share.tenantFallback": "Badminton Group",
        "share.badmintonManagement": "Badminton Management",
        "share.title": "CourtPay",
        "share.subtitle": "Track courts and balances.",
        "share.legal": "By joining, you accept the group's records.",
        "share.missingLinkCta": "Back to home",
        "share.pin.eyebrow": "Sign in",
        "share.pin.heading": "Enter your phone number and PIN",
        "share.pin.body":
          "Use the phone number you gave your admin and the 6-digit PIN.",
        "share.pin.phoneLabel": "Phone number",
        "share.pin.phonePlaceholder": "Enter your phone number",
        "share.pin.memberIdLabel": "Member ID",
        "share.pin.memberIdPlaceholder": "Paste your member ID",
        "share.pin.legacyLinkHint":
          "This link already identifies you — just enter your PIN.",
        "share.pin.legacyHeading": "Enter your PIN",
        "share.pin.legacyBody": "Use the 6-digit PIN given by your admin.",
        "share.pin.pinLabel": "PIN",
        "share.pin.pinPlaceholder": "6-digit PIN",
        "share.pin.submit": "Sign in",
        "share.pin.submitting": "Signing in…",
        "share.pin.missingToken.title": "Share link is invalid",
        "share.pin.missingToken.body":
          "Ask the person who sent it to re-share the link.",
        "share.pin.toast.invalidPin": "Wrong PIN. Please try again.",
        "share.pin.toast.locked": "Too many attempts. Contact your admin.",
        "share.pin.toast.rateLimited": "Slow down. Try again in a minute.",
        "share.pin.toast.pinRequired": "This member has no PIN set.",
        "share.pin.toast.archived": "This member has been archived.",
        "share.pin.toast.limiterUnavailable":
          "Sign-in is temporarily unavailable. Please try again in a moment.",
        "share.pin.toast.invalidShareToken":
          "This sign-in link is no longer valid. Ask your admin for a fresh link.",
        "share.pin.toast.networkError": "Network error. Please retry.",
        "share.pin.toast.success": "Welcome back.",
        "share.pin.toast.onboarding": "Signed in. Let's set up your account.",
      };
      return dict[key] ?? key;
    },
  }),
}));

jest.mock("@/lib/helpers/share-token", () => ({
  getShareToken: () => "STORAGE-TOKEN",
}));

const mockRouterPush = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockRouterPush }),
  useSearchParams: () =>
    new URLSearchParams("share_token=URL-TOKEN&name=Test+Club"),
  useParams: () => ({ tenantId: "tenant-42" }),
}));

jest.mock("sonner", () => ({
  toast: { success: mockToastSuccess, error: mockToastError },
}));

// Strip GSAP — animation is a no-op in tests. The hook just returns a
// ref so the form can still render. The setup fn isn't invoked (the
// real one defers via useEffect, which we don't trigger here).
jest.mock("@/lib/motion/gsap-context", () => ({
  useGsapContext: () => ({ current: null }),
}));

jest.mock("gsap", () => ({
  from: jest.fn(),
  fromTo: jest.fn(),
  context: () => ({ revert: () => undefined }),
  // The reduced-motion helper opens a matchMedia context. The mock mirrors
  // the real module surface: `add` registers the setup without running it,
  // so no animation is ever executed in a test.
  matchMedia: () => ({ add: () => undefined, revert: () => undefined }),
}));

import SharePinPage from "../page";
import { getPendingClaim } from "@/lib/context/storage";

/**
 * Type a PIN one cell at a time. Mirrors how a human would interact with
 * the OtpInput — each digit fills its own input.
 */
function typePin(s: typeof screen, pin: string) {
  for (let i = 0; i < pin.length; i += 1) {
    fireEvent.change(s.getByTestId(`pin-input-${i}`), {
      target: { value: pin[i] },
    });
  }
}

describe("/share/pin — ghost-PIN login", () => {
  beforeEach(() => {
    mockGhostLogin.mockReset();
    mockSetTokens.mockReset();
    mockToastSuccess.mockReset();
    mockToastError.mockReset();
    mockRouterPush.mockReset();
    localStorage.clear();
  });

  it("renders the phone + PIN fields with labels", () => {
    render(<SharePinPage />);
    expect(screen.getByTestId("pin-phone")).toBeInTheDocument();
    expect(screen.getByTestId("pin-input")).toBeInTheDocument();
    expect(screen.getByText("Phone number")).toBeInTheDocument();
    expect(screen.getByText("PIN")).toBeInTheDocument();
    expect(screen.getByTestId("pin-submit")).toBeDisabled();
  });

  it("submits the phone and routes a ghost to account creation on 200", async () => {
    // A ghost row has no account behind it (``user_id`` is null), so
    // the PIN was only a way in — the next step is creating the account.
    mockGhostLogin.mockResolvedValueOnce({
      access_token: "AT",
      refresh_token: "RT",
      user_id: null,
      member_id: "m-1",
      tenant_id: "tenant-42",
      member_name: "Bob",
      member_phone: "+84912345678",
    });

    render(<SharePinPage />);
    fireEvent.change(screen.getByTestId("pin-phone"), {
      target: { value: "0912345678" },
    });
    typePin(screen, "123456");
    fireEvent.click(screen.getByTestId("pin-submit"));

    await waitFor(() => {
      expect(mockGhostLogin).toHaveBeenCalledWith({
        share_token: "URL-TOKEN",
        phone: "0912345678",
        pin: "123456",
      });
    });
    await waitFor(() => {
      expect(mockSetTokens).toHaveBeenCalledWith("AT", "RT");
    });
    await waitFor(() => {
      expect(mockRouterPush).toHaveBeenCalledWith(
        "/register?share_token=URL-TOKEN&tenant_id=tenant-42",
      );
    });
    expect(mockToastSuccess).toHaveBeenCalledWith(
      "Signed in. Let's set up your account.",
    );
  });

  it("routes a member who already has an account into the app", async () => {
    // A linked member signs in with their PIN as the alternate auth —
    // there is no account to create.
    mockGhostLogin.mockResolvedValueOnce({
      access_token: "AT",
      refresh_token: "RT",
      user_id: "u-1",
      member_id: "m-1",
      tenant_id: "tenant-42",
      member_name: "Bob",
      member_phone: "+84912345678",
    });

    render(<SharePinPage />);
    fireEvent.change(screen.getByTestId("pin-phone"), {
      target: { value: "0912345678" },
    });
    typePin(screen, "123456");
    fireEvent.click(screen.getByTestId("pin-submit"));

    await waitFor(() => {
      expect(mockRouterPush).toHaveBeenCalledWith("/t/tenant-42/dashboard");
    });
    expect(mockToastSuccess).toHaveBeenCalledWith("Welcome back.");
  });

  it("stores the signed-in phone so the registration can pick it up", async () => {
    // The phone is the merge key: the account the member creates must
    // carry it, or the backend links a different row.
    mockGhostLogin.mockResolvedValueOnce({
      access_token: "AT",
      refresh_token: "RT",
      user_id: null,
      member_id: "m-1",
      tenant_id: "tenant-42",
      member_name: "Bob",
      member_phone: "+84912345678",
    });

    render(<SharePinPage />);
    fireEvent.change(screen.getByTestId("pin-phone"), {
      target: { value: "0912345678" },
    });
    typePin(screen, "123456");
    fireEvent.click(screen.getByTestId("pin-submit"));

    await waitFor(() => {
      expect(getPendingClaim()?.phone).toBe("0912345678");
    });
    expect(getPendingClaim()?.name).toBe("Bob");
    expect(getPendingClaim()?.tenantId).toBe("tenant-42");
  });

  it("falls back to localStorage share_token when URL omits it", async () => {
    // Re-render the page with a navigation mock that omits share_token.
    // We use ``jest.isolateModules`` to get a fresh navigation mock
    // without disturbing the other tests' state.
    const Nav = await import("next/navigation");
    const spy = jest
      .spyOn(Nav, "useSearchParams")
      .mockReturnValue(new URLSearchParams("name=Test+Club"));

    mockGhostLogin.mockResolvedValueOnce({
      access_token: "AT",
      refresh_token: "RT",
      member_id: "m-1",
    });

    render(<SharePinPage />);
    fireEvent.change(screen.getByTestId("pin-phone"), {
      target: { value: "0912345678" },
    });
    typePin(screen, "111111");
    fireEvent.click(screen.getByTestId("pin-submit"));

    await waitFor(() => {
      expect(mockGhostLogin).toHaveBeenCalledWith(
        expect.objectContaining({ share_token: "STORAGE-TOKEN" }),
      );
    });
    spy.mockRestore();
  });

  it("shows wrong-PIN toast on 401 invalid_pin and stays on page", async () => {
    const { ApiError } = await import("@/lib/api");
    mockGhostLogin.mockRejectedValueOnce(new ApiError(401, "invalid_pin"));

    render(<SharePinPage />);
    fireEvent.change(screen.getByTestId("pin-phone"), {
      target: { value: "0912345678" },
    });
    typePin(screen, "000000");
    fireEvent.click(screen.getByTestId("pin-submit"));

    await waitFor(() => {
      expect(mockToastError).toHaveBeenCalledWith(
        "Wrong PIN. Please try again.",
      );
    });
    expect(mockRouterPush).not.toHaveBeenCalled();
  });

  it("disables inputs on 423 locked and toasts contact-admin", async () => {
    const { ApiError } = await import("@/lib/api");
    mockGhostLogin.mockRejectedValueOnce(new ApiError(423, "locked"));

    render(<SharePinPage />);
    fireEvent.change(screen.getByTestId("pin-phone"), {
      target: { value: "0912345678" },
    });
    typePin(screen, "000000");
    fireEvent.click(screen.getByTestId("pin-submit"));

    await waitFor(() => {
      expect(mockToastError).toHaveBeenCalledWith(
        "Too many attempts. Contact your admin.",
      );
    });
    expect(
      (screen.getByTestId("pin-input-0") as HTMLInputElement).disabled,
    ).toBe(true);
    expect((screen.getByTestId("pin-phone") as HTMLInputElement).disabled).toBe(
      true,
    );
  });

  it("toasts slow-down on 429 rate_limited", async () => {
    const { ApiError } = await import("@/lib/api");
    mockGhostLogin.mockRejectedValueOnce(new ApiError(429, "rate_limited"));

    render(<SharePinPage />);
    fireEvent.change(screen.getByTestId("pin-phone"), {
      target: { value: "0912345678" },
    });
    typePin(screen, "000000");
    fireEvent.click(screen.getByTestId("pin-submit"));

    await waitFor(() => {
      expect(mockToastError).toHaveBeenCalledWith(
        "Slow down. Try again in a minute.",
      );
    });
  });

  it("toasts pin_required on 400", async () => {
    const { ApiError } = await import("@/lib/api");
    mockGhostLogin.mockRejectedValueOnce(new ApiError(400, "pin_required"));

    render(<SharePinPage />);
    fireEvent.change(screen.getByTestId("pin-phone"), {
      target: { value: "0912345678" },
    });
    typePin(screen, "000000");
    fireEvent.click(screen.getByTestId("pin-submit"));

    await waitFor(() => {
      expect(mockToastError).toHaveBeenCalledWith(
        "This member has no PIN set.",
      );
    });
  });

  it("toasts archived on 403", async () => {
    const { ApiError } = await import("@/lib/api");
    mockGhostLogin.mockRejectedValueOnce(new ApiError(403, "archived"));

    render(<SharePinPage />);
    fireEvent.change(screen.getByTestId("pin-phone"), {
      target: { value: "0912345678" },
    });
    typePin(screen, "000000");
    fireEvent.click(screen.getByTestId("pin-submit"));

    await waitFor(() => {
      expect(mockToastError).toHaveBeenCalledWith(
        "This member has been archived.",
      );
    });
  });

  it("falls back to network-error toast on non-ApiError throws", async () => {
    mockGhostLogin.mockRejectedValueOnce(new Error("socket hang up"));

    render(<SharePinPage />);
    fireEvent.change(screen.getByTestId("pin-phone"), {
      target: { value: "0912345678" },
    });
    typePin(screen, "000000");
    fireEvent.click(screen.getByTestId("pin-submit"));

    await waitFor(() => {
      expect(mockToastError).toHaveBeenCalledWith(
        "Network error. Please retry.",
      );
    });
  });

  it("shows missing-token empty state when neither URL nor storage has a share token", async () => {
    const Share = await import("@/lib/helpers/share-token");
    const Nav = await import("next/navigation");
    const shareSpy = jest.spyOn(Share, "getShareToken").mockReturnValue(null);
    const navSpy = jest
      .spyOn(Nav, "useSearchParams")
      .mockReturnValue(new URLSearchParams("name=Test+Club"));

    render(<SharePinPage />);
    expect(screen.getByText("Share link is invalid")).toBeInTheDocument();
    expect(
      screen.getByText("Ask the person who sent it to re-share the link."),
    ).toBeInTheDocument();
    expect(screen.queryByTestId("pin-submit")).not.toBeInTheDocument();
    shareSpy.mockRestore();
    navSpy.mockRestore();
  });

  it("toasts a friendly message when the rate limiter is unavailable", async () => {
    const { ApiError } = await import("@/lib/api");
    mockGhostLogin.mockRejectedValueOnce(
      new ApiError(503, "rate_limiter_unavailable"),
    );

    render(<SharePinPage />);
    fireEvent.change(screen.getByTestId("pin-phone"), {
      target: { value: "0912345678" },
    });
    typePin(screen, "000000");
    fireEvent.click(screen.getByTestId("pin-submit"));

    await waitFor(() => {
      expect(mockToastError).toHaveBeenCalledWith(
        "Sign-in is temporarily unavailable. Please try again in a moment.",
      );
    });
  });

  it("toasts invalid_share_token when the link is stale", async () => {
    const { ApiError } = await import("@/lib/api");
    mockGhostLogin.mockRejectedValueOnce(
      new ApiError(403, "invalid_share_token"),
    );

    render(<SharePinPage />);
    fireEvent.change(screen.getByTestId("pin-phone"), {
      target: { value: "0912345678" },
    });
    typePin(screen, "000000");
    fireEvent.click(screen.getByTestId("pin-submit"));

    await waitFor(() => {
      expect(mockToastError).toHaveBeenCalledWith(
        "This sign-in link is no longer valid. Ask your admin for a fresh link.",
      );
    });
    expect(mockRouterPush).not.toHaveBeenCalled();
  });

  it("pre-fills the member id from the ?member_id= link parameter", async () => {
    const Nav = await import("next/navigation");
    const navSpy = jest
      .spyOn(Nav, "useSearchParams")
      .mockReturnValue(
        new URLSearchParams("share_token=URL-TOKEN&member_id=m-9"),
      );

    render(<SharePinPage />);
    expect(
      (screen.getByTestId("pin-member-id") as HTMLInputElement).value,
    ).toBe("m-9");
    navSpy.mockRestore();
  });

  it("posts member_id (not phone) on a legacy ?member_id= link", async () => {
    const Nav = await import("next/navigation");
    const navSpy = jest
      .spyOn(Nav, "useSearchParams")
      .mockReturnValue(
        new URLSearchParams("share_token=URL-TOKEN&member_id=m-9"),
      );

    mockGhostLogin.mockResolvedValueOnce({
      access_token: "AT",
      refresh_token: "RT",
      member_id: "m-9",
      member_name: "Bob",
      member_phone: "+84912345678",
    });

    render(<SharePinPage />);
    typePin(screen, "123456");
    fireEvent.click(screen.getByTestId("pin-submit"));

    await waitFor(() => {
      expect(mockGhostLogin).toHaveBeenCalledWith({
        share_token: "URL-TOKEN",
        member_id: "m-9",
        pin: "123456",
      });
    });
    navSpy.mockRestore();
  });
});
