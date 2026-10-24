import { describe, it, expect, jest, beforeEach } from "bun:test";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { Trash2 } from "lucide-react";

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        "common.cancel": "Cancel",
      };
      return dict[key] ?? key;
    },
    locale: "en",
  }),
}));

import { MemberActionDialog } from "../member-action-dialog";

describe("MemberActionDialog", () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it("renders the title and description", () => {
    render(
      <MemberActionDialog
        open
        onOpenChange={() => {}}
        title="Delete account"
        description="Are you sure you want to delete this account?"
        confirmLabel="Delete"
        onConfirm={() => {}}
      />,
    );

    expect(screen.getByText("Delete account")).toBeInTheDocument();
    expect(
      screen.getByText("Are you sure you want to delete this account?"),
    ).toBeInTheDocument();
  });

  it("calls onConfirm when the confirm button is clicked", async () => {
    const onConfirm = jest.fn().mockResolvedValue(undefined);
    render(
      <MemberActionDialog
        open
        onOpenChange={() => {}}
        title="Delete account"
        description="Confirm?"
        confirmLabel="Delete"
        onConfirm={onConfirm}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Delete" }));

    await waitFor(() => {
      expect(onConfirm).toHaveBeenCalledTimes(1);
    });
  });

  it("disables the confirm button while isPending is true", () => {
    render(
      <MemberActionDialog
        open
        onOpenChange={() => {}}
        title="Delete account"
        description="Confirm?"
        confirmLabel="Delete"
        onConfirm={() => {}}
        isPending
      />,
    );

    const confirmBtn = screen.getByRole("button", { name: /Delete/ });
    expect(confirmBtn).toBeDisabled();
  });

  it("disables the confirm button when confirmDisabled is true", () => {
    render(
      <MemberActionDialog
        open
        onOpenChange={() => {}}
        title="Delete account"
        description="Confirm?"
        confirmLabel="Delete"
        onConfirm={() => {}}
        confirmDisabled
      />,
    );

    expect(screen.getByRole("button", { name: /Delete/ })).toBeDisabled();
  });

  it("also disables the cancel button while isPending is true", () => {
    render(
      <MemberActionDialog
        open
        onOpenChange={() => {}}
        title="Delete account"
        description="Confirm?"
        confirmLabel="Delete"
        onConfirm={() => {}}
        isPending
      />,
    );

    const cancelBtn = screen.getByRole("button", { name: "Cancel" });
    expect(cancelBtn).toBeDisabled();
  });

  it("applies destructive styling when tone is destructive", () => {
    render(
      <MemberActionDialog
        open
        onOpenChange={() => {}}
        title="Delete account"
        description="Confirm?"
        confirmLabel="Delete"
        tone="destructive"
        onConfirm={() => {}}
      />,
    );

    const confirmBtn = screen.getByRole("button", { name: "Delete" });
    expect(confirmBtn.className).toMatch(/text-destructive/);
  });

  it("calls onOpenChange(false) when the cancel button is clicked", () => {
    const onOpenChange = jest.fn();
    render(
      <MemberActionDialog
        open
        onOpenChange={onOpenChange}
        title="Delete account"
        description="Confirm?"
        confirmLabel="Delete"
        onConfirm={() => {}}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));

    expect(onOpenChange).toHaveBeenCalledWith(false);
  });

  it("renders children inside the body when provided", () => {
    render(
      <MemberActionDialog
        open
        onOpenChange={() => {}}
        title="Delete account"
        description="Confirm?"
        confirmLabel="Delete"
        onConfirm={() => {}}
      >
        <div data-testid="preview-row">preview content</div>
      </MemberActionDialog>,
    );

    expect(screen.getByTestId("preview-row")).toBeInTheDocument();
    expect(screen.getByText("preview content")).toBeInTheDocument();
  });

  it("renders the optional icon next to the title", () => {
    render(
      <MemberActionDialog
        open
        onOpenChange={() => {}}
        title="Delete account"
        description="Confirm?"
        confirmLabel="Delete"
        icon={Trash2}
        onConfirm={() => {}}
      />,
    );

    const titleEl = screen.getByText("Delete account");
    const headerSvg = titleEl.parentElement?.querySelector("svg");
    expect(headerSvg).toBeTruthy();
  });

  it("uses the provided cancelLabel when supplied", () => {
    render(
      <MemberActionDialog
        open
        onOpenChange={() => {}}
        title="Delete account"
        description="Confirm?"
        confirmLabel="Delete"
        cancelLabel="No way"
        onConfirm={() => {}}
      />,
    );

    expect(screen.getByRole("button", { name: "No way" })).toBeInTheDocument();
  });
});
