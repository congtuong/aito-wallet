import {
  describe,
  it,
  expect,
  jest,
} from "bun:test";
import { render, screen } from "@testing-library/react";
import type React from "react";

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => key,
    locale: "en",
  }),
}));

import { MembersListView } from "../MembersListView";
import { MemberPinDialogProvider } from "@/components/members/context/pin-dialog-context";
import type { MemberResponse } from "@/lib/types";

const baseMember: MemberResponse = {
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

const ghostMember: MemberResponse = {
  ...baseMember,
  id: "m-2",
  name: "Phantom",
  user_id: null,
};

const pinMember: MemberResponse = {
  ...baseMember,
  id: "m-3",
  name: "Pinner",
  pin_hash: "$2b$12$abc",
};

const noop = () => {};

/** The list's row menus trigger the PIN dialogs, which the page owns. */
function renderList(ui: React.ReactElement) {
  return render(
    <MemberPinDialogProvider tenantId="t-1">{ui}</MemberPinDialogProvider>,
  );
}

describe("MembersListView", () => {
  it("gives every row exactly one action menu trigger", () => {
    renderList(
      <MembersListView
        members={[baseMember, ghostMember, pinMember]}
        loading={false}
        tenantId="t-1"
        onMemberClick={noop}
        onEdit={noop}
        onSettle={noop}
        onDelete={noop}
      />,
    );

    // One trigger per row per view; jsdom doesn't apply the
    // `hidden md:block` / `md:hidden` responsive classes, so each row
    // contributes two triggers (desktop table + mobile card).
    for (const id of ["m-1", "m-2", "m-3"]) {
      expect(screen.getAllByTestId(`member-actions-${id}`).length).toBe(2);
    }
  });

  it("renders GuestBadge for ghost rows and PinLoginIndicator for real-user PIN rows", () => {
    renderList(
      <MembersListView
        members={[baseMember, ghostMember, pinMember]}
        loading={false}
        tenantId="t-1"
        onMemberClick={noop}
        onEdit={noop}
        onSettle={noop}
        onDelete={noop}
      />,
    );

    // Phantom (ghost row) renders the GuestBadge; Pinner (real-user PIN) renders
    // the PinLoginIndicator; Alice (no badge) renders neither. Badges show in
    // both desktop and mobile views since jsdom doesn't apply responsive classes.
    expect(screen.getAllByTestId("guest-badge").length).toBe(2);
    expect(screen.getAllByTestId("member-has-pin").length).toBe(2);
  });

  it("shows the phone and flags a member who cannot sign in", () => {
    renderList(
      <MembersListView
        members={[
          { ...baseMember, phone: "0900000000" },
          { ...ghostMember, phone: null },
          { ...pinMember, phone: null },
        ]}
        loading={false}
        tenantId="t-1"
        onMemberClick={noop}
        onEdit={noop}
        onSettle={noop}
        onDelete={noop}
      />,
    );

    // The phone is the member's identifier — it shows in both the
    // desktop table and the mobile card.
    expect(screen.getAllByText("0900000000").length).toBeGreaterThanOrEqual(1);
    // A member with no phone cannot sign in at the group portal, so the
    // list says so instead of showing a bare dash.
    expect(
      screen.getAllByText("members.noPhone").length,
    ).toBeGreaterThanOrEqual(2);
  });

  it("renders the empty state when members is empty", () => {
    renderList(
      <MembersListView
        members={[]}
        loading={false}
        tenantId="t-1"
        onMemberClick={noop}
        onEdit={noop}
        onSettle={noop}
        onDelete={noop}
      />,
    );

    expect(screen.getByText("members.empty.search")).toBeInTheDocument();
  });
});
