import { describe, expect, it, jest, beforeEach } from "bun:test";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import * as ReactActual from "react";

const mockGetLinkToken = jest.fn();
const mockGetStatus = jest.fn();

jest.mock("@/lib/api", () => ({
  telegramApi: {
    getLinkToken: (...args: unknown[]) => mockGetLinkToken(...args),
    getStatus: (...args: unknown[]) => mockGetStatus(...args),
  },
}));

let mockRole = "admin";
jest.mock("@/lib/hooks/use-current-tenant-member", () => ({
  useCurrentTenantMember: () => ({ id: "member-1", role: mockRole }),
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        "settings.telegram.connect": "Connect Telegram",
        "settings.telegram.linked": "Linked",
        "settings.telegram.notLinked": "Not linked",
        "settings.telegram.status": "Status",
        "settings.telegram.howTitle": "How it works",
        "settings.telegram.howBody": "Click connect to open Telegram.",
        "settings.telegram.userId": "Telegram User ID: {{id}}",
        "common.skip": "Skip",
        "telegramLink.eyebrow": "One last step",
        "telegramLink.heading": "Link your Telegram",
        "telegramLink.body": "Connect your Telegram...",
        "telegramLink.done": "Open dashboard",
      };
      return dict[key] ?? key;
    },
  }),
}));

const mockRouterPush = jest.fn();
const mockRouterRefresh = jest.fn();

jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockRouterPush, refresh: mockRouterRefresh }),
  usePathname: () => "/t/tenant-7/telegram-link",
  useSearchParams: () => new URLSearchParams(),
  useParams: () => ({ tenantId: "tenant-7" }),
}));

jest.mock("react", () => {
  return {
    ...ReactActual,
    use: <T,>(_promise: Promise<T> | T) => ({ tenantId: "tenant-7" }),
  };
});

import TelegramLinkPage from "../page";

describe("/t/[tenantId]/telegram-link", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockRouterPush.mockReset();
    mockRouterRefresh.mockReset();
  });

  it("renders the eyebrow + heading copy", () => {
    render(<TelegramLinkPage />);
    expect(screen.getByText("One last step")).toBeInTheDocument();
    expect(screen.getByText("Link your Telegram")).toBeInTheDocument();
  });

  it("sends staff to the dashboard", async () => {
    mockRole = "admin";
    render(<TelegramLinkPage />);
    fireEvent.click(screen.getByTestId("telegram-link-done"));
    await waitFor(() => {
      expect(mockRouterPush).toHaveBeenCalledWith("/t/tenant-7/dashboard");
    });
  });

  it("sends a share-flow member to their group portal", async () => {
    // A member cannot open the staff dashboard; the guard would bounce them
    // back, so the CTA targets the portal they actually use.
    mockRole = "member";
    render(<TelegramLinkPage />);
    fireEvent.click(screen.getByTestId("telegram-link-done"));
    await waitFor(() => {
      expect(mockRouterPush).toHaveBeenCalledWith("/t/tenant-7/share");
    });
  });
});
