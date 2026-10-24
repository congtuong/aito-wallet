import { describe, it, expect, jest, beforeEach } from "bun:test";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";

const mockRestore = jest.fn();

jest.mock("@/lib/api", () => ({
  memberApi: {
    restore: mockRestore,
  },
}));

jest.mock("sonner", () => ({
  toast: {
    success: jest.fn(),
    error: jest.fn(),
  },
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        "members.archive.restoreTitle": "Restore member",
        "members.archive.restoreConfirm":
          "Restore this member? All history will be available again.",
        "members.archive.confirm": "Restore",
        "members.archive.cancel": "Cancel",
        "members.archive.restored": "Member restored",
        "members.archive.restoreFailed": "Failed to restore",
        "common.loading": "Loading...",
      };
      return dict[key] ?? key;
    },
    locale: "en",
  }),
}));

import { RestoreMemberDialog } from "../RestoreMemberDialog";

describe("RestoreMemberDialog", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockRestore.mockResolvedValue({});
  });

  it("shows the member name in the dialog body", () => {
    render(
      <RestoreMemberDialog
        tenantId="t1"
        memberId="m1"
        memberName="Alice Archived"
        open
        onOpenChange={() => {}}
        onRestored={() => {}}
      />,
    );

    expect(screen.getByText("Alice Archived")).toBeInTheDocument();
    expect(
      screen.getByText(
        /Restore this member\? All history will be available again\./,
      ),
    ).toBeInTheDocument();
  });

  it("calls memberApi.restore when the Restore button is confirmed", async () => {
    const onRestored = jest.fn();
    render(
      <RestoreMemberDialog
        tenantId="t1"
        memberId="m1"
        memberName="Alice Archived"
        open
        onOpenChange={() => {}}
        onRestored={onRestored}
      />,
    );

    const confirmBtn = screen.getByRole("button", { name: "Restore" });
    fireEvent.click(confirmBtn);

    await waitFor(() => {
      expect(mockRestore).toHaveBeenCalledWith("t1", "m1");
    });
    await waitFor(() => {
      expect(onRestored).toHaveBeenCalled();
    });
  });

  it("calls onOpenChange(false) when Cancel is clicked", () => {
    const onOpenChange = jest.fn();
    render(
      <RestoreMemberDialog
        tenantId="t1"
        memberId="m1"
        memberName="Alice Archived"
        open
        onOpenChange={onOpenChange}
        onRestored={() => {}}
      />,
    );

    const cancelBtn = screen.getByRole("button", { name: "Cancel" });
    fireEvent.click(cancelBtn);

    expect(onOpenChange).toHaveBeenCalledWith(false);
  });

  it("shows an error toast when restore fails", async () => {
    const { toast } = await import("sonner");
    mockRestore.mockRejectedValueOnce(new Error("Phone collision"));

    render(
      <RestoreMemberDialog
        tenantId="t1"
        memberId="m1"
        memberName="Alice Archived"
        open
        onOpenChange={() => {}}
        onRestored={() => {}}
      />,
    );

    const confirmBtn = screen.getByRole("button", { name: "Restore" });
    fireEvent.click(confirmBtn);

    await waitFor(() => {
      expect(toast.error).toHaveBeenCalled();
    });
  });
});
