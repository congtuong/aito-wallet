import { describe, it, expect, jest } from "bun:test";
import { render, screen, fireEvent } from "@testing-library/react";
import type React from "react";

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => key,
    locale: "en",
  }),
}));

import { MemberActionMenu } from "../MemberActionMenu";
import { MemberPinDialogProvider } from "@/components/members/context/pin-dialog-context";
import type { MemberResponse } from "@/lib/types";

const member: MemberResponse = {
  id: "m-1",
  tenant_id: "t-1",
  user_id: "user-1",
  name: "Alice",
  phone: "0900000000",
  balance: 0,
  remaining_debt: 0,
  credit: 0,
  role: "member",
  joined_at: "2026-01-01T00:00:00Z",
};

const noop = () => {};

/** The PIN dialogs live above the list, so the action menu needs the
 *  provider to render at all — the menu items are their triggers. */
function renderWithProvider(ui: React.ReactElement) {
  return render(
    <MemberPinDialogProvider tenantId="t-1">{ui}</MemberPinDialogProvider>,
  );
}

/** Radix portals the items and only mounts them once the trigger opens the
 *  menu. jsdom has no real PointerEvent, so the keyboard path is the one the
 *  trigger handles reliably in tests. */
function openMenu(memberId = "m-1") {
  fireEvent.keyDown(screen.getByTestId(`member-actions-${memberId}`), {
    key: "Enter",
  });
}

describe("MemberActionMenu", () => {
  it("hides every action behind a single trigger until opened", () => {
    renderWithProvider(
      <MemberActionMenu
        member={member}
        onEdit={noop}
        onSettle={noop}
        onDelete={noop}
      />,
    );

    expect(screen.getByTestId("member-actions-m-1")).toBeInTheDocument();
    expect(screen.queryByTestId("reset-pin-m-1")).toBeNull();
    expect(screen.queryByTestId("set-pin-m-1")).toBeNull();
  });

  it("offers the PIN actions once opened", () => {
    renderWithProvider(
      <MemberActionMenu
        member={member}
        onEdit={noop}
        onSettle={noop}
        onDelete={noop}
      />,
    );
    openMenu();

    expect(screen.getByTestId("reset-pin-m-1")).toBeInTheDocument();
    expect(screen.getByTestId("set-pin-m-1")).toBeInTheDocument();
  });

  it("offers the merge action to admins", () => {
    renderWithProvider(
      <MemberActionMenu
        member={member}
        onEdit={noop}
        onSettle={noop}
        onDelete={noop}
        isAdmin
        onMerge={noop}
      />,
    );
    openMenu();

    expect(screen.getByTestId("merge-member-m-1")).toBeInTheDocument();
  });

  it("hides the merge action from non-admins", () => {
    renderWithProvider(
      <MemberActionMenu
        member={member}
        onEdit={noop}
        onSettle={noop}
        onDelete={noop}
      />,
    );
    openMenu();

    expect(screen.queryByTestId("merge-member-m-1")).toBeNull();
  });

  it("only offers settling when the member owes money", () => {
    renderWithProvider(
      <MemberActionMenu
        member={{ ...member, remaining_debt: 50_000 }}
        onEdit={noop}
        onSettle={noop}
        onDelete={noop}
      />,
    );
    openMenu();

    expect(
      screen.getByText("members.settleDebts"),
    ).toBeInTheDocument();
  });

  it("deletes from the menu", () => {
    const onDelete = jest.fn();
    renderWithProvider(
      <MemberActionMenu
        member={member}
        onEdit={noop}
        onSettle={noop}
        onDelete={onDelete}
      />,
    );
    openMenu();

    fireEvent.click(screen.getByText("members.action.delete"));

    expect(onDelete).toHaveBeenCalledWith("m-1");
  });
});
