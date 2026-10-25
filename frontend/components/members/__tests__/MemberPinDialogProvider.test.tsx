// The PIN dialogs survive the member list changing under them.
//
// The dialogs used to live inside the table row they belong to. A row
// disappears the moment the search filters that member out — and the
// dialog inside it went with the row, so the admin's half-typed PIN
// vanished the instant they clicked "Set PIN".
//
// The dialogs live above the list now, so the list can change underneath
// them without touching them.

import { describe, it, expect, jest, beforeEach, afterEach } from "bun:test";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import type React from "react";

jest.mock("sonner", () => ({
  toast: {
    success: jest.fn(),
    error: jest.fn(),
  },
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string, vars?: Record<string, string | number>) =>
      vars
        ? `${key}:${Object.entries(vars)
            .map(([k, v]) => `${k}=${v}`)
            .join(",")}`
        : key,
    locale: "en",
  }),
}));

import { memberApi } from "@/components/members/api/member";
import { MemberPinDialogProvider } from "@/components/members/context/pin-dialog-context";
import { SetPinButton } from "@/components/members/SetPinButton";

describe("the member PIN dialogs", () => {
  const originalSetMemberPin = memberApi.setMemberPin;

  beforeEach(() => {
    jest.clearAllMocks();
    memberApi.setMemberPin = jest.fn().mockResolvedValue({ ok: true });
  });

  afterEach(() => {
    memberApi.setMemberPin = originalSetMemberPin;
  });

  it("keeps the set-PIN dialog open when the row that opened it goes away", () => {
    // The row opens the dialog; the search then filters that row out of
    // the list and it unmounts.
    const { rerender } = render(
      <MemberPinDialogProvider tenantId="t1">
        <SetPinButton tenantId="t1" memberId="m1" memberName="Alice" />
      </MemberPinDialogProvider>,
    );

    fireEvent.click(screen.getByTestId("set-pin-m1"));
    expect(screen.getByTestId("set-pin-dialog")).toBeInTheDocument();

    // The list re-renders without that row.
    rerender(
      <MemberPinDialogProvider tenantId="t1">
        <SetPinButton tenantId="t1" memberId="m2" memberName="Bob" />
      </MemberPinDialogProvider>,
    );

    expect(screen.getByTestId("set-pin-dialog")).toBeInTheDocument();
    // And it is still the member it was opened for.
    expect(screen.getByLabelText("members.setPin.label").id).toBe(
      "set-pin-input-m1",
    );
  });

  it("puts the cursor in the PIN field, not back in the search box", async () => {
    // The dialog mounts already open. Its focus effect has to run once
    // the panel exists — otherwise the keystrokes meant for the PIN went
    // to whatever was focused before (the search box behind the modal).
    render(
      <MemberPinDialogProvider tenantId="t1">
        <SetPinButton tenantId="t1" memberId="m1" memberName="Alice" />
      </MemberPinDialogProvider>,
    );

    fireEvent.click(screen.getByTestId("set-pin-m1"));

    const input = await screen.findByLabelText("members.setPin.label");
    await waitFor(() => {
      expect(document.activeElement).toBe(input);
    });
  });

  it("still sets the PIN for the member the dialog was opened for", async () => {
    render(
      <MemberPinDialogProvider tenantId="t1">
        <SetPinButton tenantId="t1" memberId="m1" memberName="Alice" />
      </MemberPinDialogProvider>,
    );

    fireEvent.click(screen.getByTestId("set-pin-m1"));
    const input = await screen.findByLabelText("members.setPin.label");
    fireEvent.change(input, { target: { value: "246810" } });
    fireEvent.click(screen.getByTestId("set-pin-confirm"));

    await waitFor(() => {
      expect(memberApi.setMemberPin).toHaveBeenCalledWith("t1", "m1", "246810");
    });
  });
});
