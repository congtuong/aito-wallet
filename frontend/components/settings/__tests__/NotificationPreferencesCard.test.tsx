import { beforeEach, describe, expect, jest, test } from "bun:test";

import { fireEvent, render, screen, waitFor } from "@testing-library/react";

const mockGet = jest.fn();
const mockUpdate = jest.fn();

jest.mock("@/components/settings/api/notification-preferences", () => ({
  notificationPreferencesApi: {
    get: (...args: unknown[]) => mockGet(...args),
    update: (...args: unknown[]) => mockUpdate(...args),
  },
}));

jest.mock("sonner", () => ({
  toast: { success: jest.fn(), error: jest.fn() },
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({ t: (key: string) => key, locale: "en" }),
}));

import { NotificationPreferencesCard } from "../profile/NotificationPreferencesCard";

const preferences = {
  in_app: true,
  telegram: true,
  email: true,
  telegram_linked: false,
  telegram_available: false,
  email_available: true,
};

describe("NotificationPreferencesCard", () => {
  beforeEach(() => {
    mockGet.mockReset();
    mockUpdate.mockReset();
  });

  test("shows in-app as always on and disables the selected channel", async () => {
    mockGet.mockResolvedValue(preferences);
    mockUpdate.mockResolvedValue({ ...preferences, telegram: false });

    render(<NotificationPreferencesCard t={(key) => key} />);

    expect(
      await screen.findByText("profile.notifications.alwaysOn"),
    ).toBeInTheDocument();

    const switches = screen.getAllByRole("switch");
    expect(switches).toHaveLength(2);
    expect(switches[0]).toHaveAttribute("aria-checked", "true");

    fireEvent.click(switches[0]);

    await waitFor(() => {
      expect(mockUpdate).toHaveBeenCalledWith({ telegram: false });
    });
    await waitFor(() => {
      expect(screen.getAllByRole("switch")[0]).toHaveAttribute(
        "aria-checked",
        "false",
      );
    });
  });

  test("shows an availability hint for an unlinked Telegram account", async () => {
    mockGet.mockResolvedValue(preferences);

    render(<NotificationPreferencesCard t={(key) => key} />);

    expect(
      await screen.findByText("profile.notifications.telegram.notLinked"),
    ).toBeInTheDocument();
  });
});
