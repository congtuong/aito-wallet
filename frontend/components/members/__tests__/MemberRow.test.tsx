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
    t: (key: string) => key,
    locale: "en",
  }),
}));

import { MemberRow } from "../MemberRow";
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

describe("MemberRow", () => {
  beforeEach(() => {
    // noop
  });

  it("renders the member row with name", () => {
    render(
      <table>
        <tbody>
          <MemberRow
            member={baseMember}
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
});