import { describe, it, expect, jest, beforeEach } from "bun:test";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";

const mockShareTokenGet = jest.fn();
const mockToastSuccess = jest.fn();
const mockToastError = jest.fn();

jest.mock("@/lib/api", () => ({
  shareTokenApi: { get: (...a: unknown[]) => mockShareTokenGet(...a) },
}));

jest.mock("sonner", () => ({
  toast: { success: mockToastSuccess, error: mockToastError },
}));

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        "members.shareLink": "Share Link",
        "members.shareCopied": "Copied group share link!",
        "members.shareMissing": "No share token available for this group.",
        "members.shareFailed": "Could not copy share link. Try again.",
      };
      return dict[key] ?? key;
    },
    locale: "en",
  }),
}));

import { CopyTenantShareLinkButton } from "../CopyTenantShareLinkButton";

describe("CopyTenantShareLinkButton", () => {
  beforeEach(() => {
    mockShareTokenGet.mockReset();
    mockToastSuccess.mockReset();
    mockToastError.mockReset();
  });

  it("copies the tenant portal link with the share token in the URL", async () => {
    mockShareTokenGet.mockResolvedValue({ share_token: "tok-1" });
    const writeText = jest.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText },
      configurable: true,
      writable: true,
    });

    render(<CopyTenantShareLinkButton tenantId="tenant-1" />);
    fireEvent.click(screen.getByTestId("copy-tenant-share-link"));

    await waitFor(() => {
      expect(writeText).toHaveBeenCalledWith(
        `${window.location.origin}/t/tenant-1/share?share_token=tok-1`,
      );
    });
    expect(mockToastSuccess).toHaveBeenCalledWith("Copied group share link!");
  });

  it("toasts an error when the tenant has no share token", async () => {
    mockShareTokenGet.mockResolvedValue({ share_token: null });

    render(<CopyTenantShareLinkButton tenantId="tenant-1" />);
    fireEvent.click(screen.getByTestId("copy-tenant-share-link"));

    await waitFor(() => {
      expect(mockToastError).toHaveBeenCalledWith(
        "No share token available for this group.",
      );
    });
  });

  it("toasts an error when the token cannot be fetched", async () => {
    mockShareTokenGet.mockRejectedValue(new Error("boom"));

    render(<CopyTenantShareLinkButton tenantId="tenant-1" />);
    fireEvent.click(screen.getByTestId("copy-tenant-share-link"));

    await waitFor(() => {
      expect(mockToastError).toHaveBeenCalledWith(
        "Could not copy share link. Try again.",
      );
    });
  });
});
