import {
  describe,
  it,
  expect,
  jest,
  beforeEach,
} from "bun:test";
import { render, screen } from "@testing-library/react";

jest.mock("@/lib/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => {
      const dict: Record<string, string> = {
        "members.ghost.tooltip":
          "Ghost member — not yet linked to a user account.",
        "members.linked.tooltip": "Linked to",
      };
      return dict[key] || key;
    },
    locale: "en",
  }),
}));

import { MemberRow } from "../MemberRow";
import type { MemberResponse } from "@/lib/types";

const baseMember: MemberResponse = {
  id: "m-1",
  tenant_id: "t-1",
  user_id: null,
  name: "Alice",
  phone: "0900000000",
  balance: 0,
  remaining_debt: 0,
  credit: 0,
  role: "member",
  joined_at: "2026-01-01T00:00:00Z",
  has_pin: false,
};

const noop = () => {};

describe("MemberRow", () => {
  beforeEach(() => {
    // noop
  });

  it("renders ghost badge when user_id is null", () => {
    const member: MemberResponse = { ...baseMember, user_id: null };
    render(
      <table>
        <tbody>
          <MemberRow
            member={member}
            onClick={noop}
            onEdit={noop}
            onSettle={noop}
            onResetPin={noop}
            onDelete={noop}
          />
        </tbody>
      </table>,
    );
    expect(screen.getByTestId("ghost-badge")).toBeInTheDocument();
    expect(screen.queryByTestId("linked-user-pill")).not.toBeInTheDocument();
  });

  it("renders linked-user pill when linked_user is present", () => {
    const member: MemberResponse = {
      ...baseMember,
      user_id: "user-99",
      linked_user: {
        id: "user-99",
        name: "Alice Real",
        email: "alice@example.com",
        avatar_url: null,
      },
    };
    render(
      <table>
        <tbody>
          <MemberRow
            member={member}
            onClick={noop}
            onEdit={noop}
            onSettle={noop}
            onResetPin={noop}
            onDelete={noop}
          />
        </tbody>
      </table>,
    );
    expect(screen.getByTestId("linked-user-pill")).toBeInTheDocument();
    expect(screen.getByText("Alice Real")).toBeInTheDocument();
    expect(screen.queryByTestId("ghost-badge")).not.toBeInTheDocument();
  });

  it("renders both badges when member has linked_user but is also a ghost edge case", () => {
    // Edge case: a ghost (user_id null) that somehow carries a linked_user
    // — when this happens, both indicators are surfaced so admins notice.
    const member: MemberResponse = {
      ...baseMember,
      user_id: null,
      linked_user: {
        id: "user-1",
        name: "Linked Name",
        email: "x@x.com",
        avatar_url: null,
      },
    };
    render(
      <table>
        <tbody>
          <MemberRow
            member={member}
            onClick={noop}
            onEdit={noop}
            onSettle={noop}
            onResetPin={noop}
            onDelete={noop}
          />
        </tbody>
      </table>,
    );
    expect(screen.getByTestId("ghost-badge")).toBeInTheDocument();
    expect(screen.getByTestId("linked-user-pill")).toBeInTheDocument();
  });

  it("renders neither badge when member has user_id and no linked_user", () => {
    const member: MemberResponse = {
      ...baseMember,
      user_id: "user-1",
      linked_user: null,
    };
    render(
      <table>
        <tbody>
          <MemberRow
            member={member}
            onClick={noop}
            onEdit={noop}
            onSettle={noop}
            onResetPin={noop}
            onDelete={noop}
          />
        </tbody>
      </table>,
    );
    expect(screen.queryByTestId("ghost-badge")).not.toBeInTheDocument();
    expect(screen.queryByTestId("linked-user-pill")).not.toBeInTheDocument();
  });
});