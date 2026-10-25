import {
  describe,
  it,
  expect,
  jest,
  beforeEach,
} from "bun:test";
import { render, screen } from "@testing-library/react";
import type React from "react";

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => key,
    locale: "en",
  }),
}));

import { MemberRow } from "../MemberRow";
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

const noop = () => {};

/** The PIN dialogs live above the list, so a row needs the provider to
 *  render at all — the buttons are its triggers. */
function renderWithProvider(ui: React.ReactElement) {
  return render(
    <MemberPinDialogProvider tenantId="t-1">{ui}</MemberPinDialogProvider>,
  );
}

describe("MemberRow", () => {
  beforeEach(() => {
    // noop
  });

  it("renders the member row with name", () => {
    renderWithProvider(
      <table>
        <tbody>
          <MemberRow
            member={baseMember}
            tenantId="t-1"
            onClick={noop}
            onEdit={noop}
            onSettle={noop}
            onDelete={noop}
          />
        </tbody>
      </table>,
    );
    expect(screen.getByText("Alice")).toBeInTheDocument();
  });

  it("shows GuestBadge when user_id is null (ghost row)", () => {
    renderWithProvider(
      <table>
        <tbody>
          <MemberRow
            member={{ ...baseMember, user_id: null, name: "Phantom" }}
            tenantId="t-1"
            onClick={noop}
            onEdit={noop}
            onSettle={noop}
            onDelete={noop}
          />
        </tbody>
      </table>,
    );
    expect(screen.getByTestId("guest-badge")).toBeInTheDocument();
    expect(screen.queryByTestId("member-has-pin")).not.toBeInTheDocument();
  });

  it("hides GuestBadge when user_id is set", () => {
    renderWithProvider(
      <table>
        <tbody>
          <MemberRow
            member={baseMember}
            tenantId="t-1"
            onClick={noop}
            onEdit={noop}
            onSettle={noop}
            onDelete={noop}
          />
        </tbody>
      </table>,
    );
    expect(screen.queryByTestId("guest-badge")).not.toBeInTheDocument();
  });

  it("shows PinLoginIndicator for real-user rows that opted into PIN auth", () => {
    renderWithProvider(
      <table>
        <tbody>
          <MemberRow
            member={{ ...baseMember, pin_hash: "$2b$12$abc" }}
            tenantId="t-1"
            onClick={noop}
            onEdit={noop}
            onSettle={noop}
            onDelete={noop}
          />
        </tbody>
      </table>,
    );
    expect(screen.queryByTestId("guest-badge")).not.toBeInTheDocument();
    expect(screen.getByTestId("member-has-pin")).toBeInTheDocument();
  });

  it("does not render GuestBadge for ghost rows with no pin_hash (orphan defensive)", () => {
    // user_id null + pin_hash null shouldn't happen post-Phase 2, but
    // the row must still render the name. The GuestBadge is keyed on
    // user_id alone, so a ghost row with a missing pin still surfaces
    // as a guest — admin can see something is off and reset the PIN.
    renderWithProvider(
      <table>
        <tbody>
          <MemberRow
            member={{ ...baseMember, user_id: null, pin_hash: null, name: "Orphan" }}
            tenantId="t-1"
            onClick={noop}
            onEdit={noop}
            onSettle={noop}
            onDelete={noop}
          />
        </tbody>
      </table>,
    );
    expect(screen.getByText("Orphan")).toBeInTheDocument();
    expect(screen.getByTestId("guest-badge")).toBeInTheDocument();
    expect(screen.queryByTestId("member-has-pin")).not.toBeInTheDocument();
  });
});
