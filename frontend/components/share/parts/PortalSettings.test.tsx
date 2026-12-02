import { beforeEach, describe, expect, it, jest } from "bun:test";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import type { MemberMeResponse } from "@/components/members/types/member";

/**
 * The session `useAuth` reports. The share portal must gate account APIs on
 * this, not on `member.user_id`: a linked member who signs in with the group
 * PIN carries `is_ghost: true` while their member row still has a user id.
 */
const session: { current: { id: string; is_ghost?: boolean } | null } = {
  current: null,
};

const mockLogout = jest.fn();
jest.mock("@/components/cash-out/context/auth", () => ({
  useAuth: () => ({
    user: session.current,
    logout: (...args: unknown[]) => mockLogout(...args),
  }),
}));

const mockPush = jest.fn();
jest.mock("next/navigation", () => ({
  useRouter: () => ({
    push: (...args: unknown[]) => mockPush(...args),
  }),
}));

const mockPrefsGet = jest.fn();
jest.mock("@/components/settings/api/notification-preferences", () => ({
  notificationPreferencesApi: {
    get: (...args: unknown[]) => mockPrefsGet(...args),
    update: jest.fn(),
  },
}));

const mockGetStatus = jest.fn();
const mockGetLinkToken = jest.fn();
jest.mock("@/components/settings/api/telegram", () => ({
  telegramApi: {
    getStatus: (...args: unknown[]) => mockGetStatus(...args),
    getLinkToken: (...args: unknown[]) => mockGetLinkToken(...args),
  },
}));

jest.mock("sonner", () => ({
  toast: { success: jest.fn(), error: jest.fn() },
}));

import { PortalSettings } from "./PortalSettings";

const mockTab = {
  closed: false,
  opener: null as unknown,
  location: { href: "" },
  close: jest.fn(),
};

const tenantId = "tenant-1";

function member(overrides: Partial<MemberMeResponse>): MemberMeResponse {
  return {
    id: "member-me",
    tenant_id: tenantId,
    user_id: "user-1",
    name: "Me",
    email: "me@example.com",
    phone: "+84900000000",
    role: "member",
    has_pin: true,
    ...overrides,
  };
}

const preferences = {
  in_app: true,
  telegram: false,
  email: false,
  telegram_linked: false,
  telegram_available: true,
  email_available: true,
};

beforeEach(() => {
  session.current = null;
  mockLogout.mockReset();
  mockPush.mockReset();
  mockTab.closed = false;
  mockTab.location.href = "";
  mockTab.close.mockReset();
  (window as unknown as { open: unknown }).open = jest.fn(() => mockTab);
  mockPrefsGet.mockReset();
  mockPrefsGet.mockResolvedValue(preferences);
  mockGetStatus.mockReset();
  mockGetStatus.mockResolvedValue({ is_linked: false });
  mockGetLinkToken.mockReset();
  mockGetLinkToken.mockResolvedValue({ token: "t", bot_username: "bot" });
});

describe("portal settings", () => {
  it("offers the account channels and Telegram for an account session", async () => {
    session.current = { id: "user-1" };
    render(
      <PortalSettings
        tenantId={tenantId}
        member={member({})}
        onChangePin={() => {}}
        onLogout={() => {}}
      />,
    );

    expect(screen.getByText("Me")).toBeTruthy();
    expect(screen.getByText("Me").closest("section")).not.toBeNull();
    expect(screen.getByText("me@example.com")).toBeTruthy();
    expect(await screen.findByText("profile.notifications.inApp.title")).toBeTruthy();
    expect(await screen.findByText("settings.telegram.connect")).toBeTruthy();
    expect(screen.getByText("share.portal.settings.appearance.title")).toBeTruthy();
    expect(screen.getByText("common.language")).toBeTruthy();
    expect(screen.getByText("common.theme")).toBeTruthy();
    expect(mockPrefsGet).toHaveBeenCalledTimes(1);
    expect(mockGetStatus).toHaveBeenCalledWith(tenantId);

    // Connect navigates to the bot directly — it must not render a link for
    // the member to copy, and the redirect target is the minted token.
    fireEvent.click(screen.getByTestId("portal-settings-telegram-connect"));
    await waitFor(() =>
      expect(mockTab.location.href).toBe("https://t.me/bot?start=t"),
    );
    expect(mockGetLinkToken).toHaveBeenCalledWith(tenantId);
    await waitFor(() =>
      expect(
        screen.getByTestId("portal-settings-telegram-connect"),
      ).not.toBeDisabled(),
    );
    expect(screen.queryByText(/t\.me\//)).toBeNull();
    expect(
      screen.queryByTestId("portal-settings-account-cta"),
    ).toBeNull();
  });

  it("offers registration — and no account APIs — for an unlinked PIN session", async () => {
    session.current = { id: "member-me", is_ghost: true };
    render(
      <PortalSettings
        tenantId={tenantId}
        member={member({ user_id: null, has_pin: true })}
        onChangePin={() => {}}
        onLogout={() => {}}
      />,
    );

    expect(screen.getByTestId("portal-settings-account-cta")).toBeTruthy();
    expect(screen.getByText("share.portal.createAccount")).toBeTruthy();
    expect(screen.getByText("share.portal.settings.guest.body")).toBeTruthy();
    fireEvent.click(screen.getByTestId("portal-settings-account-cta"));
    expect(mockPush).toHaveBeenCalledTimes(1);
    expect(mockPush.mock.calls[0][0]).toStartWith(
      "/register?tenant_id=tenant-1",
    );
    expect(mockLogout).not.toHaveBeenCalled();
    expect(screen.queryByText("profile.notifications.inApp.title")).toBeNull();
    expect(screen.queryByText("settings.telegram.connect")).toBeNull();
    expect(mockPrefsGet).not.toHaveBeenCalled();
    expect(mockGetStatus).not.toHaveBeenCalled();
  });

  it("offers account sign-in — and no account APIs — for a linked PIN session", async () => {
    session.current = { id: "user-1", is_ghost: true };
    render(
      <PortalSettings
        tenantId={tenantId}
        member={member({ user_id: "user-1", has_pin: true })}
        onChangePin={() => {}}
        onLogout={() => {}}
      />,
    );

    expect(screen.getByTestId("portal-settings-account-cta")).toBeTruthy();
    expect(
      screen.getByText("share.portal.settings.guest.signIn"),
    ).toBeTruthy();
    expect(
      screen.getByText("share.portal.settings.guest.linkedBody"),
    ).toBeTruthy();
    expect(screen.queryByText("share.portal.createAccount")).toBeNull();
    fireEvent.click(screen.getByTestId("portal-settings-account-cta"));
    expect(mockLogout).toHaveBeenCalledTimes(1);
    expect(mockPush).toHaveBeenCalledWith(
      `/login?next=${encodeURIComponent("/t/tenant-1/share/settings")}`,
    );
    // The PIN session must be gone before the login page mounts, or its
    // `?next=` effect bounces the still-live session straight back.
    expect(mockLogout.mock.invocationCallOrder[0]).toBeLessThan(
      mockPush.mock.invocationCallOrder[0],
    );
    expect(screen.queryByText("profile.notifications.inApp.title")).toBeNull();
    expect(screen.queryByText("settings.telegram.connect")).toBeNull();
    expect(mockPrefsGet).not.toHaveBeenCalled();
    expect(mockGetStatus).not.toHaveBeenCalled();
  });

  it("reports the PIN state and offers change PIN and sign out", async () => {
    session.current = { id: "user-1" };
    const onChangePin = jest.fn();
    const onLogout = jest.fn();
    render(
      <PortalSettings
        tenantId={tenantId}
        member={member({ has_pin: false })}
        onChangePin={onChangePin}
        onLogout={onLogout}
      />,
    );

    await screen.findByText("profile.notifications.inApp.title");
    await screen.findByText("share.portal.settings.telegram.notLinked");
    expect(
      screen.getByText("share.portal.settings.security.pinNotSet"),
    ).toBeTruthy();
    fireEvent.click(screen.getByText("share.portal.changePin"));
    expect(onChangePin).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByText("common.logout"));
    expect(onLogout).toHaveBeenCalledTimes(1);
  });
});
