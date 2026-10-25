import { describe, it, expect, jest, beforeEach, afterEach } from "bun:test";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import type React from "react";

const mockSetMemberPin = jest.fn();
const mockToastSuccess = jest.fn();
const mockToastError = jest.fn();

jest.mock("sonner", () => ({
  toast: {
    success: mockToastSuccess,
    error: mockToastError,
  },
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string, vars?: Record<string, string | number>) => {
      const dict: Record<string, string> = {
        "members.setPin.button": "Set PIN",
        "members.setPin.title": "Set PIN",
        "members.setPin.body":
          "Choose the 6-digit PIN Alice will use to sign in with their phone number.",
        "members.setPin.label": "New 6-digit PIN",
        "members.setPin.confirm": "Set PIN",
        "members.setPin.cancel": "Cancel",
        "members.setPin.success": "PIN set for Alice",
        "members.setPin.error": "Failed to set the PIN. Try again.",
        "members.setPin.forbidden": "Only an admin can set a PIN for a member.",
        "members.setPin.invalid": "The PIN must be exactly 6 digits.",
      };
      const template = dict[key] ?? key;
      if (!vars) return template;
      return template.replace(/\{\{\s*(\w+)\s*\}\}/g, (_, name: string) =>
        String(vars[name] ?? ""),
      );
    },
    locale: "en",
  }),
}));

import { memberApi } from "@/components/members/api/member";
import { SetPinButton } from "../SetPinButton";
import { MemberPinDialogProvider } from "@/components/members/context/pin-dialog-context";

/** The dialog lives above the list, so the button is only a trigger —
 *  it needs the provider to open anything. */
function renderWithProvider(ui: React.ReactElement) {
  return render(
    <MemberPinDialogProvider tenantId="t1">{ui}</MemberPinDialogProvider>,
  );
}

describe("SetPinButton", () => {
  const originalSetMemberPin = memberApi.setMemberPin;

  beforeEach(() => {
    jest.clearAllMocks();
    mockSetMemberPin.mockResolvedValue({ ok: true });
    memberApi.setMemberPin = mockSetMemberPin;
  });

  afterEach(() => {
    memberApi.setMemberPin = originalSetMemberPin;
  });

  it("sets a chosen PIN for the member and reports success", async () => {
    renderWithProvider(
      <SetPinButton tenantId="t1" memberId="m1" memberName="Alice" />,
    );

    fireEvent.click(screen.getByTestId("set-pin-m1"));

    const input = await screen.findByLabelText("New 6-digit PIN");
    fireEvent.change(input, { target: { value: "246810" } });
    fireEvent.click(screen.getByTestId("set-pin-confirm"));

    await waitFor(() => {
      expect(mockSetMemberPin).toHaveBeenCalledWith("t1", "m1", "246810");
    });
    await waitFor(() => {
      expect(mockToastSuccess).toHaveBeenCalledWith("PIN set for Alice");
    });
  });

  it("refuses a PIN that is not six digits", async () => {
    renderWithProvider(
      <SetPinButton tenantId="t1" memberId="m1" memberName="Alice" />,
    );

    fireEvent.click(screen.getByTestId("set-pin-m1"));

    const input = await screen.findByLabelText("New 6-digit PIN");
    fireEvent.change(input, { target: { value: "24681" } });

    expect(screen.getByTestId("set-pin-confirm")).toBeDisabled();
    expect(mockSetMemberPin).not.toHaveBeenCalled();
  });

  it("reports a refusal from the backend", async () => {
    mockSetMemberPin.mockRejectedValue(
      Object.assign(new Error("Admin permissions required"), { status: 403 }),
    );

    renderWithProvider(
      <SetPinButton tenantId="t1" memberId="m1" memberName="Alice" />,
    );

    fireEvent.click(screen.getByTestId("set-pin-m1"));

    const input = await screen.findByLabelText("New 6-digit PIN");
    fireEvent.change(input, { target: { value: "246810" } });
    fireEvent.click(screen.getByTestId("set-pin-confirm"));

    await waitFor(() => {
      expect(mockToastError).toHaveBeenCalledWith(
        "Only an admin can set a PIN for a member.",
      );
    });
  });
});
