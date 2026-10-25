import { describe, it, expect, jest } from "bun:test";
import { render, screen } from "@testing-library/react";

jest.mock("@/components/members/context/locale-context", () => ({
  useLocale: () => ({
    t: (key: string) => key,
    locale: "en",
  }),
}));

import { MemberActionMenu } from "../MemberActionMenu";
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

describe("MemberActionMenu", () => {
  it("offers a Set PIN action next to the reset one", () => {
    render(
      <MemberActionMenu
        member={member}
        tenantId="t-1"
        onEdit={noop}
        onSettle={noop}
        onDelete={noop}
      />,
    );

    expect(screen.getByTestId("reset-pin-m-1")).toBeInTheDocument();
    expect(screen.getByTestId("set-pin-m-1")).toBeInTheDocument();
  });
});
